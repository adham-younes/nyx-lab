# S33 — weETH pools-service static closure + router-residue / donation-surface control

Tick: 2026-12-26T01:24Z. Stage: `post_window_readonly` (grant `G-5c3e21e6a836` expired
2026-12-25T04:45Z).
Chain access: `eth_call` / `eth_getCode` / `eth_getBalance` only. **Read-only** — no fork, no
transaction, no gate operation, no wrapper. RPC `https://ethereum-rpc.publicnode.com`,
pins **block 26,711,220 / 26,711,227** (`0x19794b4` / `0x19794bb`).

Work item `s8_weeth_service_closure`: `AmmPoolsServiceWeEth` (`0x6966defb…a318`) is the one
pools-service variant that had **never been read end-to-end**. S24 read the legacy variant, S25 read
the stETH variant, S14 measured only its *four provide input paths* dynamically. This tick reads the
deployed source (Sourcify sources bundle, 44 files) and pins the router-residue control that the
whole-claim / whole-balance credit surfaces (M-024, M-025, M-029) depend on.

Harness (new): `findings/harness/weeth-service-closure-pin.py`.
Raw: `findings/snapshots/20261226T0140Z/weeth-service-residue.txt` (this tick) +
`findings/snapshots/20261226T0140Z/freeze-margin.txt` (standing watch, §5).

> **VERDICT — no finding.** The weETH service is the stETH/legacy pattern plus parameter-branched
> input routing; its redeem pays **weETH from the treasury via base `_redeem`** (no unwrap, no ETH
> output), every branch mints from the *actual* weETH amount received, and the only privileged writer
> is the appointed rebalancer. The one residual asymmetry (whole-claim `getTotalEtherClaimOf(router)`
> credit) still needs a **donor** — the router's live eETH claim is **1 wei**. Class CLOSED.

---

## 1. M-109 (OBSERVED) — deployed weETH-service surface = 5 external state-changing functions

Contract under review: `AmmPoolsServiceWeEth` `0x6966defb920d4d0aa8886feddc7f84e1b1c5a318`,
runtime **23,380 bytes**, direct deploy (not a proxy), solc 0.8.26. It is the delegatecall target the
in-scope router `0x16d10400…26fd` uses for the weETH routes (`address(this) == router`, external
caller is `msg.sender`).

| function | gate | pays / mints to |
|---|---|---|
| `provideLiquidity(poolAsset,inputAsset,beneficiary,amount)` payable | **none** (permissionless); branch by *parameter value*; `amount > 0` | mints ipweETH to `beneficiary`, pulls/derives weETH |
| `provideLiquidityWeEthToAmmPoolWeEth(beneficiary,weEthAmount)` | none; `weEthAmount > 0` | mints ipweETH to `beneficiary`, `transferFrom(msg.sender→treasury)` |
| `provideLiquidityWeEth(beneficiary,weEthAmount)` payable (base) | none | → base `_provideLiquidity` |
| `redeemFromAmmPoolWeEth(beneficiary,ipTokenAmount)` | none; burns **`msg.sender`** | pays **weETH** from treasury (base `_redeem`) |
| `rebalanceBetweenAmmTreasuryAndAssetManagementWeEth()` | `isAppointedToRebalanceInAmm` → `CALLER_NOT_APPOINTED_TO_REBALANCE` | treasury ↔ AM only |

Same gate posture as the stETH build (S25 §1): nothing unguarded that should be gated; the only
gated writer is the rebalancer. The generic `provideLiquidity` is payable but only the
`inputAsset == eth` branch checks `msg.value` (S14/M-025b already measured the refund).

## 2. M-110 (OBSERVED) — every provide branch mints from the *received* amount; redeem pays weETH

From the deployed source (`AmmPoolsServiceWeEth.sol`):

- **weETH branch** — `_provideLiquidityWeEthToAmmPoolWeEth(beneficiary, inputAssetAmount, msg.sender)`:
  `safeTransferFrom(msg.sender, treasury, weEthAmount)` then `ipTokenAmount = weEthAmount*1e18/exchangeRate`.
  `weEthAmount == inputAssetAmount` (weETH is not fee-on-transfer). Value-conservative.
- **eETH branch** — `_wrapEethToWeEth(inputAssetAmount, msg.sender)` returns the actual `weEth.wrap`
  output, then `_provideLiquidityWeEthToAmmPoolWeEth(..., iporProtocolRouter)` transfers that weETH
  **from the router** (`safeTransfer`). The mint uses the wrap output, not the input.
- **ETH branch** — `require(msg.value == inputAssetAmount)` → `_depositEthToEethLiquidityPoolExternal`
  → `_wrapEethToWeEth` → provide from router.
- **WETH branch** — `_unwrapWethToEth` (pulls WETH to router, `withdraw`) → deposit ETH → wrap → provide.

`_depositEthToEethLiquidityPoolExternal` returns `getTotalEtherClaimOf(iporProtocolRouter)` — the
router's **whole** eETH claim, not the delta (the M-024/M-025 class). `_wrapEethToWeEth` does
`approve(weEth, inputAssetAmount)` then `weEth.wrap(inputAssetAmount)`; S14 measured the allowance
back to 0 after every call (consumed in the same tx), so no standing allowance.

**redeem** — `redeemFromAmmPoolWeEth` → base `AmmPoolsServiceBaseV1._redeem`: checks
`ipTokenAmount <= ipToken.balanceOf(msg.sender)`, burns `msg.sender`, and does
`asset.safeTransferFrom(treasury, beneficiary, amountToRedeem)` with `asset == weETH`. **No unwrap,
no ETH output** — confirmed from source, closing the "does the weETH redeem return ETH?" gap.

Route liveness (this pin): `router.redeemFromAmmPoolWeEth(deadbeef, 1)` from an EOA holding 0 ipweETH
→ **`IPOR_403`** (data-bearing burn-check revert), not an empty/`IPOR_012` revert ⇒ the selector is
routed and the path is alive (M-064 analogue for weETH).

## 3. M-111 (OBSERVED) — router residue at the pin is dust: the credit surfaces need a donor

The M-024 (eETH whole-claim), M-025b (msg.value), M-029 (stETH whole-balance) credits are only
profitable if a **non-donor** can strand value on the router. Live residue, block 26,711,227:

| router holds | amount |
|---|---|
| ETH | `0` wei |
| stETH | `1` wei |
| weETH | `0` |
| WETH | `0` |
| eETH | `1` wei |
| `getTotalEtherClaimOf(router)` | `1` wei |

⇒ there is **1 wei** capturable by the whole-claim credit and **1 wei** by the whole-balance credit.
A donor who transfers more simply loses their own donation net of the 0.5 % redeem fee (arithmetic in
S14/M-025, S16/M-029). No in-protocol flow strands value (all four provide paths return router
ETH/WETH/weETH to 0 — S14/M-025), so the residue cannot be grown by a third party. Not payable.

## 4. Verdict

`s8_weeth_service_closure` = **written census, no defect** (the expected result). The weETH service is
the same hardened pattern as stETH/legacy; the only asymmetry (whole-claim credit) remains
donor-gated at 1 wei. The 12-contract surface is now **fully read**, including this variant.

## 5. Standing watch (M-108, OBSERVED) — no falsification trigger fired

`freeze-margin-mechanism-probe.py` at **block 26,711,220** (74 blocks after S32's pin 26,711,146):

- **9/9** EIP-1967 impl slots **SAME** as the S30/S32 baseline (incl. the stETH `AmmStorage` proxy
  `0x08a8Ec03…` → `0x95257efe…`).
- stETH buckets unchanged: `iporPublicationFee = 360000000000000000`, `treasuryBucket =
  711770259375914196`; `maxWithdraw == convertToAssets` (**NAV−maxWithdraw = 0**).
- **freeze margin** stETH `30.346538483085669924` (**96.5887 %**); weETH `0.486320372188819794`
  (**100 %**, AM empty).
- mechanism still reproduces (collatPF = lhs+1 ⇒ `SafeCast: value must be positive`, visible from the
  in-scope router; boundary collatPF = lhs−rhs ⇒ LP = 0 exactly); all bucket writers still answer
  `IPOR_008` (`0x83849d95`) from an EOA.
- margin drift vs S32 = `2,651,910,230,800` wei over 74 blocks = **2.99e9 wei/s** = the out-of-scope
  Fusion-vault fee (S25/M-034, −2.985e9/s); not an anomaly.

None of S32 §4's re-open triggers is met. Freeze class stays CLOSED; no payable candidate; S28 verdict
stands.

## 6. Repro

```bash
python3 findings/harness/freeze-margin-mechanism-probe.py            # standing watch, latest block
python3 findings/harness/weeth-service-closure-pin.py                # this tick's residue/liveness pin
# deployed source of the weETH service:
curl -sL "https://sourcify.dev/server/v2/contract/1/0x6966defb920d4d0aa8886feddc7f84e1b1c5a318?fields=sources" \
  -o /tmp/weeth_svc.json   # 44 source files; AmmPoolsServiceWeEth.sol + AmmPoolsServiceWeEthBaseV1.sol
```
