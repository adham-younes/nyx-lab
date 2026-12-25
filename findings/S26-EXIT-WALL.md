# S26 — stETH AM vault: exit wall is real, root cause is the third-party vault ⇒ NOT PAYABLE

Tick: 2026-12-25T05:20Z–05:40Z (post-window, read-only). Stage: `post_window_readonly`.
Work item: `s3d_steth_vault_fuse_config` — decide the payability of M-081/M-082 (the exit wall).
Pins: 26,705,266 / 26,705,275 / 26,705,277 / 26,705,278 (all `latest` during the tick).
Chain access: `eth_call` + `eth_getLogs` only. **No transaction, no fork, no gate operation.**

Objects:

| role | address | scope |
|---|---|---|
| stETH AM vault (`Fusion stETH looping Ethereum`) | `0xb8a451107a9f87fde481d4d686247d6e43ed715e` | out of scope (third party) |
| stETH treasury (`AmmTreasuryEthProxy`) | `0x63395edaf74a80aa1155db7cd9bba976a88dee4e` | in scope |
| weETH AM vault | `0x087b40429637F5366175b1C9379613b01d00a860` | out of scope (third party) |
| weETH treasury | `0x77Fe3a8E8d1d73Df54Ca07674Bf1bD6C5841e3b5` | in scope |
| ipstETH | `0xc40431b6c510aeb45fbb5e21e40d49f12b0c1f0c` | in scope |
| router | `0x16d104009964e694761C0bf09d7Be49B7E3C26fd` | in scope |

---

## 1. OBSERVED — vault surface at pin 26,705,266

```
stETH vault 0xb8a45110…715e
  asset()                     = 0xae7ab9…fe84 (stETH)
  totalAssets                 = 1973197692066953955850
  totalSupply                 = 178866130025621427589414
  balanceOf(treasury)         = 2844611436591447877984 shares
  convertToAssets(shares)     = 31380903252647573623   (= the treasury's NAV)
  idle stETH in vault         = 2249785440619149175
  maxWithdraw(treasury)       = 31380903252647573623   (= 100 % of NAV)
  maxRedeem(treasury)         = 2844611436591447877984
  getUnrealizedManagementFee  = 11956389057082770
  authority()                 = 0xa3281cd6a4b7e4d324ba06be334861e867fa7238

weETH vault 0x087b4042…a860
  totalAssets = 0 · totalSupply = 0 · balanceOf(treasury) = 0 · idle = 0 · maxWithdraw = 0
```

**OBSERVED:** `maxWithdraw` reports the whole NAV (31.3809 stETH) while the vault holds only
2.249785440619148869 stETH of idle asset ⇒ `maxWithdraw` over-reports realizable liquidity by **13.83×**
(this is the M-081/M-082 asymmetry, re-measured at this pin).

**OBSERVED (new, closes the weETH half of the question):** the weETH AM vault is **empty** — zero
supply, zero assets, zero treasury shares. The weETH pool's whole position sits in its treasury, so the
exit wall **does not exist on weETH**; it is a stETH-pool-only condition.

## 2. OBSERVED — the exact synchronous withdraw bound (bisection, 24 steps)

`IERC4626.withdraw(uint256,address,address)` simulated with `from = owner = treasury`:

```
withdraw(1)                    -> OK
withdraw(31e18)                -> REVERT  Error("BALANCE_EXCEEDED")  (0x08c379a0…)
largest OK withdraw            = 2269354820251464843 wei   (2.269354820251464843 stETH)
first reverting withdraw       = 2269356667995452880 wei
bound - idle                   =   19569379632315668 wei   (0.019569379632315668 stETH)
```

**OBSERVED:** the vault can pay **2.2694 stETH** synchronously, i.e. idle **+ 0.01957 stETH**.
**INFERRED:** the extra 0.01957 stETH is the payout the instant-withdraw fuse(s) can source from their
markets at this pin — the vault ABI (Sourcify v2 `abi`) exposes no `instantWithdrawalFusesLength()` /
`getInstantWithdrawalFuses()` getter, so the fuse *configuration* itself is **UNKNOWN**; only its
realized capacity is measured.

## 3. OBSERVED — the in-scope redeem path inherits the wall (end-to-end, no fork)

`redeemFromAmmPoolStEth(address beneficiary, uint256 ipTokenAmount)` on the router, `from` = an address
whose ipstETH balance was set with an `eth_call` **state override** (ipstETH `_balances` is storage slot 2;
verified by overriding slots 0–3 and reading back `balanceOf`):

```
# block 26705275  rate = 1162257370968869833  treasury_float = 25622013893001175 (0.025622 stETH)
redeem 0.0100 ipstETH (~0.0116 stETH gross) -> OK
redeem 0.5000 ipstETH (~0.5811 stETH gross) -> OK
redeem 1.0000 ipstETH (~1.1623 stETH gross) -> OK
redeem 1.9000 ipstETH (~2.2083 stETH gross) -> OK
redeem 1.9500 ipstETH (~2.2664 stETH gross) -> OK
redeem 1.9600 ipstETH (~2.2780 stETH gross) -> REVERT Error("BALANCE_EXCEEDED")
redeem 2.0000 ipstETH (~2.3245 stETH gross) -> REVERT Error("BALANCE_EXCEEDED")
redeem 2.5000 ipstETH (~2.9056 stETH gross) -> REVERT Error("BALANCE_EXCEEDED")
redeem 3.0000 ipstETH (~3.4868 stETH gross) -> REVERT Error("BALANCE_EXCEEDED")
redeem 10.000 ipstETH (~11.6226 stETH gross) -> REVERT Error("BALANCE_EXCEEDED")

MAX single redeem = 1959310172142068038 wei ipstETH (1.959310172 ipstETH)
                  = 2.277222690 stETH gross  = 7.507 % of the 30.334801147402448036 stETH LP
```

**OBSERVED:** the ceiling is the **vault's** error string (`BALANCE_EXCEEDED`), propagated verbatim
through `AmmPoolsServiceStEth` → router; there is no IPOR-side error code in the revert. The pool's own
float (0.0256 stETH) is 0.08 % of LP, so **92.5 % of the LP can only be redeemed if the vault pays**.

Arithmetic consistency check (INFERRED): gross 2.277222690 − 0.5 % fee = 2.265836 stETH net; minus the
0.025622 float leaves 2.240214 stETH to pull from the vault, which is below the 2.269355 bound — so the
redeem ceiling sits exactly where the *withdraw* ceiling says it should.

## 4. OBSERVED — the in-scope treasury has no asynchronous exit path

`eth_call` to `0x63395eda…ee4e` with 128 zero bytes of args:

```
requestRedeem(uint256,address,address)                  -> revert, data 0x        (selector not present)
redeemFromRequest(uint256,address,address)              -> revert, data 0x        (selector not present)
withdrawFromAssetManagementInternal(uint256)            -> revert IPOR_008 (router-only, selector present)
depositToAssetManagementInternal(uint256)               -> revert IPOR_008 (router-only, selector present)
ammAssetManagement()                                    -> OK
getLiquidityPoolBalance()                               -> OK
```

**OBSERVED:** the treasury exposes only the *synchronous* AM pair. The Fusion vault offers an async
`requestRedeem` / `redeemFromRequest` flow (both in the vault ABI), but the in-scope AMM has **no way to
use it**. **INFERRED:** the AMM's exit is therefore hard-bounded by the vault's instant liquidity; neither
an LP nor the appointed rebalancer can queue an async redemption.

## 5. OBSERVED — the idle stock is not replenished on a useful timescale

```
idle stETH in vault, sampled at 0/5/20/60/120 blocks back: 2249785440619149175 (identical)
   (blocks ≥ ~150 back return 403 on this RPC — historical state not served)
stETH Transfer logs to/from the vault, coverage = last ~10,000 blocks (~33 h), 5/7 chunks OK, 2 × 403:
  IN  (stETH -> vault): 3 events, 0.003082211 / 0.004142160 / 0.004000000 stETH, total 0.011224371 stETH
  OUT (vault -> stETH): 2 events, 0.002528718 / 0.004958565 stETH,             total 0.007487283 stETH
  no inflow in the last 2,000 blocks
```

**OBSERVED:** over ~33 h the vault received 0.0112 stETH and paid out 0.0075 stETH in 5 small transfers;
the idle stock did not change at all across the 120 blocks the RPC would serve.
**INFERRED:** refilling a drained 2.27 stETH of idle at the observed ~0.003–0.004 stETH per event would
take hundreds of events; the wall is structural, not a transient.

## 6. Payability — NOT PAYABLE

1. **OBSERVED (program rules).** The IPOR Immunefi page lists as *prohibited*: "Any testing on mainnet or
   public testnet deployed code; all testing should be done on local-forks…" and **"Any testing with
   pricing oracles or third-party smart contracts"**, and **"Any denial of service attacks that are
   executed against project assets"**. Smart-contract Critical is a flat **$1,000**.
2. **OBSERVED (root cause is out of scope).** The revert is raised inside `0xb8a45110…715e`, an IPOR
   **Fusion** vault — not one of the 11 in-scope addresses. The in-scope contracts do nothing wrong: they
   call `withdraw` with the correct amount, propagate the vault's revert atomically, and keep the
   treasury+storage arithmetic exact (S24/M-075, S25/M-077).
3. **OBSERVED (no value effect).** Nothing is mispriced or lost: the rate and the LP valuation are
   NAV-based and agree to the wei; the wall only bounds *how much* can be paid per call.
4. Therefore the candidate is a **liveness/design risk inherited from a third-party contract**, which this
   program explicitly excludes from testing and does not pay for. Reporting it would be a "misrepresentation
   of assets" risk under the program's own prohibited-activities clause.

**HYPOTHESIS (recorded, not claimed, would belong to the vault's own program):** because one redeem of
1.9593 ipstETH empties the window, an LP willing to pay the 0.5 % redeem fee (~0.0114 stETH) can take the
whole window once and leave the remaining ~92.5 % of LP with a 0.0196 stETH window until the vault refills
— a cheap griefing DoS. Not measurable as an IPOR bug, and IPOR's code cannot fix it except by choosing a
different AM or adding an async path.

**Class CLOSED as not payable.** M-081/M-082 now have a measured payability verdict; do not re-open
without a new in-scope mechanism (e.g. evidence that the AMM *itself* mis-reports or mis-books the
position, which S24/S25 already refuted).

## 7. Reproduce

```bash
# 1. vault surface + withdraw bisection + treasury async surface + idle sampling
python3 findings/harness/vault-exit-wall-probe.py            # -> findings/snapshots/20261225T0530Z/vault-exit-wall.raw
# 2. end-to-end redeem ladder (state override on ipstETH balances, slot 2) -> redeem-ladder.raw
# 3. vault idle history from stETH Transfer logs -> vault-idle-history.raw
```

Raw outputs in `findings/snapshots/20261225T0530Z/`:
`vault-exit-wall.raw`, `redeem-ladder.raw`, `vault-idle-history.raw`.

## 8. Method notes (reusable)

- **`eth_call` state overrides work on `ethereum-rpc.publicnode.com`** (3rd param
  `{addr:{stateDiff:{slot:value}}}`). This removes the need for a fork/anvil to simulate a *token holder*
  that does not exist. Locate an ERC-20 balance slot by overriding candidate slots 0–3 with a sentinel and
  reading `balanceOf` back — for ipstETH the mapping is at **slot 2**.
- A state-override holder does **not** change `totalSupply`, so the exchange rate stays the real one; that
  is exactly what is wanted when the object under test is a *withdrawal bound*, not the accounting.
- `eth_getLogs` on this RPC: ranges > ~2,000 blocks or older than ~10,000 blocks return **403**; loop in
  2,000-block chunks, count the 403s, and state the real coverage instead of assuming the whole span.
- `eth_call` historical state is only served for the last ~120 blocks; deeper pins need an archive node
  (same M-008 constraint).
