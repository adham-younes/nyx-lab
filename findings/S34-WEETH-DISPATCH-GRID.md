# S34 — weETH generic-provide dispatcher grid (deployed) + standing watch

Tick: 2026-12-26T01:45Z. Stage: `post_window_readonly` (grant `G-5c3e21e6a836` expired 2026-12-25T04:45Z).
Chain access: `eth_call` only. **Read-only** — no fork, no transaction, no gate operation, no wrapper.
RPC `https://ethereum-rpc.publicnode.com`, pins **block 26,711,318 / 26,711,321** (`0x1979516` / `0x1979519`).

Work item `s9_weeth_dispatch_grid`. S33 read `AmmPoolsServiceWeEth` statically and stated that
`provideLiquidity(poolAsset,inputAsset,beneficiary,amount)` "branches by parameter value". That left one
open question with payable upside: **is the if-chain exhaustive on the deployed bytecode, or can an
out-of-pair input fall through into a branch that mints ipweETH without a matching asset pull?**
This tick answers it empirically with a discriminator grid, and re-runs the standing watch.

Harness (new): `findings/harness/weeth-provide-dispatch-grid.py`
Raw: `findings/snapshots/20261226T0145Z/{weeth-dispatch-grid.txt,freeze-margin.txt,weeth-service-residue.txt}`

> **VERDICT — no finding.** The deployed dispatcher is exhaustive: every pair outside
> `{weETH}×{weETH,eETH,ETH,WETH}` reverts `UnsupportedAssetPair("IPOR_017", poolAsset, inputAsset)` with both
> addresses echoed, and every non-ETH branch reverts **inside the token pull**, i.e. upstream of the mint.
> The ETH branch (positive control) minted `81,160,555,936,692,434` ipweETH for 0.1 ETH of value. No
> free-mint path, no cross-asset credit. S28 verdict stands.

---

## 1. M-112 (OBSERVED) — dispatcher grid, all 11 cases, one block

Command:

```bash
python3 findings/harness/weeth-provide-dispatch-grid.py
# RPC=https://ethereum-rpc.publicnode.com block=26711318 (0x1979516)
# getIpTokenExchangeRate(weETH) = 1108586957762390199
```

Call shape: router `0x16d10400…26fd`, selector `provideLiquidity(address,address,address,uint256)` =
`0x0e2b403e` (routed; S13/S31), `beneficiary = 0x…BEEF01`, `from` = fresh EOA `0x…deadbeef` (0 balance) or a
funded EOA for the value case.

| # | poolAsset → inputAsset | value | outcome | detail |
|---|---|---|---|---|
| 1 | weETH, weETH, amount=0 | 0 | REVERT | `WrongAmount("IPOR_004", 0)` — chain-entry guard |
| 2 | weETH, weETH, 1e18 | 0 | REVERT | `Error("ERC20: insufficient allowance")` — **pull** from caller |
| 3 | weETH, eETH, 1e18 | 0 | REVERT | `0x8d6f21e1` = eETH `TransferAmountExceedsAllowance()` — **pull** from caller |
| 4 | weETH, WETH, 1e17 | 0 | REVERT | `Error("SafeERC20: low-level call failed")` — **pull** (WETH9 returns false) |
| 5 | weETH, ETH, 1e17 | 1e17 | **OK** | `ipTokenAmount = 81160555936692434` (implied weETH in `89973533796162162`) |
| 6 | weETH, ETH, 1e17 | 1 | REVERT | `WrongAmount("IPOR_006", 1)` — `msg.value != inputAssetAmount` |
| 7 | weETH, USDC, 1e6 | 0 | REVERT | `UnsupportedAssetPair("IPOR_017", poolAsset=0xCd5f…b7ee, inputAsset=0xA0b8…eB48)` |
| 8 | weETH, DAI, 1e18 | 0 | REVERT | `UnsupportedAssetPair("IPOR_017", …, inputAsset=0x6B17…1d0F)` |
| 9 | **stETH**, weETH, 1e18 | 0 | REVERT | `UnsupportedAssetPair("IPOR_017", poolAsset=0xae7a…7fE84, inputAsset=0xCd5f…b7ee)` |
| 10 | **0x0**, weETH, 1e18 | 0 | REVERT | `UnsupportedAssetPair("IPOR_017", poolAsset=0x00…00, …)` |
| 11 | **ETH**, ETH, 1e17 | 1e17 | REVERT | `UnsupportedAssetPair("IPOR_017", poolAsset=0xEeee…EEeE, …)` |

**OBSERVED (deployed source, quoted):** the chain is exactly four `if` blocks
(`poolAsset == weEth && inputAsset == {weEth,eEth,eth,wEth}`) followed by
`revert IporErrors.UnsupportedAssetPair(IporErrors.ASSET_NOT_SUPPORTED, poolAsset, inputAsset)`; there is no
`else` branch and no default path. Rows 7–11 are the live confirmation that the terminal revert is what
executes, with the *caller-supplied* pair echoed back (so the revert is not a proxy/dispatch artifact).

**OBSERVED (mint ordering, deployed source `AmmPoolsServiceWeEth._provideLiquidityWeEthToAmmPoolWeEth`):**
cap check → `exchangeRate = _getExchangeRate(actualLiquidityPoolBalance)` → **asset pull**
(`safeTransferFrom(weEthFrom,…)` / `safeTransfer(ammTreasury,…)` when `weEthFrom == router`) → **then**
`ipTokenAmount = weEthAmount*1e18/exchangeRate` → `ipToken.mint(beneficiary, ipTokenAmount)`. Rows 2–4 revert
in the pull step, therefore **no mint can occur for a caller that does not deliver the asset**; a free-mint
patch would have to break this ordering, and the deployed order is the safe one.

**OBSERVED (positive control, row 5):** 0.1 ETH of value minted `81,160,555,936,692,434` ipweETH. S14/M-025
measured `81,164,939,487,462,886…887` for the same 0.1 ETH of value at pin 26,703,977; the difference is the
exchange-rate drift `1.108569…` → `1.1085869…` (fee accrual), not a value discontinuity. The eETH leg is the
M-024 whole-claim credit and the residue that makes it exploitable is 1 wei (§3).

**METHOD NOTE (new, binding):** an unknown 4-byte revert selector must be **identified from verified source**,
not guessed. Row 3 answered `0x8d6f21e1`; a 34-name guess list (`InvalidAmount()`, `InvalidCaller()`,
`ERC20InsufficientAllowance(address,address,uint256)`, …) matched nothing. Fetching the eETH UUPS impl
(`0x360894a7…` slot → `0xd1901dd36cbf4a81386d0162df2707f7ddb60527`, Sourcify `exact_match`, 34 files) and
re-hashing every `error` declaration in it found `TransferAmountExceedsAllowance()` in `src/core/EETH.sol`
= `0x8d6f21e1`. Corollary: a **bubbled token custom error** is a positive proof that the service reached the
transfer, which is exactly the discriminator this grid needs.

---

## 2. M-113 (OBSERVED) — standing watch GREEN at block 26,711,318

`python3 findings/harness/freeze-margin-mechanism-probe.py` (98 blocks after S33's pin 26,711,220):

- **9/9** EIP-1967 impl slots **SAME** as the S30/S32/S33 baseline (router `0xcc735caf…61d6`,
  stETH/weETH treasuries `0x30ae182c…153c` / `0xb1c0ccb1…f0c0`, legacy treasuries `0x866d…`/`0xabcb…`, storages
  `0x91c3…`/`0x6228…`/`0x4f4f…`, stETH storage `0x95257efe…a281`).
- stETH buckets unchanged (`collatPF 0`, `collatRF 0`, `iporPublicationFee 36e16`, `treasuryBucket
  711770259375914196`, `liqDeposits 0`); `maxWithdraw == convertToAssets` (**NAV−maxWithdraw = 0**).
- **freeze margin** stETH `30.346534935259818155` (**96.5887 %** of float+maxWithdraw); weETH
  `0.486320372188819794` (**100 %**, AM leg empty: shares 0, maxWithdraw 0).
- margin drift vs S33 = `3,547,825,851,769` wei over 98 blocks = `3.62e10` wei/block ≈ `3.0e9` wei/s, which is
  the out-of-scope Fusion-vault fee (S25/M-034, −2.985e9/s) — expected, not an anomaly.
- mechanism still reproduces: `collatPF = lhs+1` ⇒ `SafeCast: value must be positive` from
  `treasury.getLiquidityPoolBalance()` **and** from the in-scope `router.getIpTokenExchangeRate(stETH)`;
  boundary `collatPF = lhs−rhs` ⇒ LP = 0 exactly; no-override control = `1162708723983654835`.
- bucket writers still refuse an EOA: `updateStorageWhenTransferToTreasuryInternal` /
  `…CharlieTreasuryInternal` ⇒ `0x83849d95` + `IPOR_008`; `updateStorageWhenOpenSwapPayFixedInternal` ⇒ empty
  revert data (ABI decode, i.e. the gate/prelude fires first — recorded, not interpreted).

None of S32 §4's re-open triggers fired: no impl change, no writer lost `onlyRouter`, no `openSwap*` unpaused,
`maxWithdraw == convertToAssets`, residue is dust.

## 3. M-114 (OBSERVED) — router residue unchanged, still dust

`python3 findings/harness/weeth-service-closure-pin.py` @ block **26,711,321**:

| router holds | amount |
|---|---|
| ETH | `0` |
| stETH | `1` wei |
| weETH | `0` |
| WETH | `0` |
| eETH | `1` wei |
| `getTotalEtherClaimOf(router)` | `1` wei |

weETH service runtime still 23,380 B; `redeemFromAmmPoolWeEth` from an EOA holding 0 ipweETH still answers
`IPOR_403` (routed + alive). ⇒ the M-024 / M-025b / M-029 whole-balance credits remain worth **1 wei**
without a donor; no in-protocol flow strands value.

## 4. Verdict & standing policy

`s9_weeth_dispatch_grid` = **negative result, class closed**: the only permissionless weETH entry point that
takes an arbitrary asset pair is exhaustive and value-conservative on the deployed bytecode. No new surface,
no payable candidate; **S28 verdict stands.**

Standing policy unchanged (watch only). Re-open static review only if: (i) an impl slot changes, (ii) a bucket
writer loses `onlyRouter`, (iii) an `openSwap*` selector is unpaused, (iv) `maxWithdraw < convertToAssets` on
any pool, or (v) a non-dust router residue appears. Renewal is operator-held
(`findings/RENEWAL-REQUEST.md`); execution stays paused (post-window).

## 5. Repro

```bash
python3 findings/harness/weeth-provide-dispatch-grid.py            # this tick, M-112
python3 findings/harness/freeze-margin-mechanism-probe.py          # standing watch, M-113
python3 findings/harness/weeth-service-closure-pin.py              # residue, M-114
# identify an unknown revert selector from verified source (eETH example):
#   EIP-1967 impl slot 0x360894a7… -> 0xd1901dd3…0527 -> Sourcify v2 sources -> hash every `error`
```
