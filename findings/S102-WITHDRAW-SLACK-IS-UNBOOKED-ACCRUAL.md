# S102 — the "pays above maxWithdraw" slack is the UNBOOKED market accrual booked by `withdraw` itself (M-367/M-370 UNKNOWN closed)

Tick `s75`, 2026-12-30T01:2xZ (sandbox clock). Stage `post_window_readonly` (grant `G-5c3e21e6a836`
expired 2026-12-25T04:45Z).
**Read-only: `eth_call` / `eth_getStorageAt` / `debug_traceCall` only. No transaction, no fork, no gate.**
Head during the tick: 26,739,717 → 26,739,817. RPC `https://eth.drpc.org`. Pins: watch at head,
model at **26,739,700** (`0x19803F4`) — the same pin S101/M-367 used, so the numbers are comparable.
Harness: `findings/harness/withdraw-ceiling-static-model.py` (new — `<POOL> <block>` bisect mode,
`model <POOL> <block>` trace mode). Source: Sourcify `exact_match` 5453398, 47 sources, solc 0.8.26
(already on disk at `findings/snapshots/s95-20261229T0504Z/usdc-vault-sourcify.json`).
Raw: `findings/snapshots/s102-20261230T0124Z/` (`usdt-model.raw`, `usdt-model-trace.raw`,
`usdc-model-trace.raw`).

Per-tick watch (`env -u RPC -u NYX_RPC bash findings/harness/standing-watch.sh s75`):

```
WATCH 0x1980462 | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0 emerg_not_owner=0
# SUMMARY 24 paused / 52 not-paused of 76 state-changing selectors; 7 not present in impl compare set
WIRING GREEN - every pointer matches the S2/S20 baseline
```

Coverage byte-identical to s65–s74 (stETH 1.035293x, weETH 1.000000x, USDC surplus 708.639481, USDT
898.585890). `pycryptodome` installed first (thirteenth tick in a row). Per-tick fee read at head
26,739,817: `getWithdrawFee()` = **10,410,065,415,962,150** (unchanged since M-356), stETH `idle` =
**2,251,443,348,425,784,830** (bit-identical), `ceil(idle/(1−fee))` = **2,275,127,575,314,467,793** =
M-361's value ⇒ M-361's falsifiable prediction holds at a sixteenth pin, no re-bisect needed.

## M-371 (OBSERVED) — the bisected ceiling IS the ERC-4626 check, not market liquidity

`debug_traceCall` (callTracer) is **available on drpc for archive blocks** — first use in this
engagement. Tracing `withdraw(ceiling+1, treasury, treasury)` at 26,739,700 returns a 100-byte revert:

```
0xfe9cceec
  0000…28bc58e600eF718B9E97d294098abecb8c96b687      owner     = treasury
  0000…00000000000000000000000000000004016ac518      assets    = 17,203,643,672
  0000…00000000000000000000000000000004016ac517      maxAssets = 17,203,643,671
```

`0xfe9cceec` = `ERC4626ExceededMaxWithdraw(address,uint256,uint256)`.

- OBSERVED: the binding constraint at the ceiling is OZ 5.x `maxWithdraw(owner)`, evaluated **inside**
  `withdraw`, and that value is **17,203,643,671** — identical to the bisected ceiling. M-367's
  253,751-wei "slack" is this number minus the public getter, not a liquidity headroom.
- OBSERVED (same trace): `_withdrawFromMarkets(assets+10, idle)` succeeded — the Aave USDT fuse pulled
  `assets+10` (idle 11,111,648,450 → 17,203,643,682), then the balance fuse re-read the market, then
  the ERC-4626 check fired. The market leg had **more** than enough; it was never the wall.
- INFERRED: M-370's reading ("both 47-source pools accept `withdraw` above `maxWithdraw` ⇒ share-bound
  with headroom") is arithmetically right but **mis-attributed**. The correct statement is M-373.

## M-372 (OBSERVED, refutation) — the management-fee realization is NOT the cause

The obvious candidate was `_realizeManagementFee()` (it zeroes the unrealized fee that `totalAssets()`
subtracts, before `super.withdraw` re-checks). Model, wei-exact, at the pin:

| quantity | value |
|---|---|
| `totalAssets()` public | 73,514,541,576 |
| `getUnrealizedManagementFee()` F | 9,390,807 |
| `gross` = TA + F | 73,523,932,383 |
| fee shares `fs_mgmt` = floor(F·(TS+10²)/(TA+1)) | 844,816,286 |
| predicted inside cap = floor(bal·(gross+1)/(TS+fs_mgmt+10²)) | **17,203,389,921** |
| observed inside cap | 17,203,643,671 |
| residual | **+253,750 wei** |

- OBSERVED: fee realization explains **1 wei** of a 253,751-wei slack. Refuted as the mechanism.

## M-373 (OBSERVED) — the slack is the unbooked market accrual, minus the performance fee it triggers

`PlasmaVault.withdraw` runs, in this order (verified source, 47-source build):

1. `_realizeManagementFee()` — mints `fs_mgmt`, zeroes the unrealized fee.
2. `_withdrawFromMarkets(assets+10, idle)` → for each touched market `_updateMarketsBalances`:
   `balanceFuse.balanceOf()` (fresh) → `updateTotalAssetsInMarket` → `addToTotalAssetsInAllMarkets(delta)`.
   **`totalAssets()` is refreshed here, before the check.**
3. `_addPerformanceFee(totalAssetsBefore)` — mints shares for `mulDiv(delta, perfFee, 1e4)`.
4. `super.withdraw` → `maxWithdraw(owner)` on the **refreshed** state.

So `slack = [(idle_after − idle_0) + (fresh_market − stored_market)] − perf_fee_share_dilution`.
Reconstructed from the trace's own numbers:

| quantity | USDT @26,739,700 | USDC @26,739,700 |
|---|---|---|
| public `maxWithdraw` | 17,203,389,920 | 90,581,607,286 |
| bisected ceiling = inside cap (M-371) | 17,203,643,671 | 90,582,095,870 |
| slack | 253,751 | 488,584 |
| idle before → after | 11,111,648,450 → 17,203,643,682 | 11,267,850,294 → 90,582,095,881 |
| stored market balance | 62,054,939,830 | 153,941,079,466 |
| fresh market balance (balance fuse, post-withdraw) | 55,964,148,244 | 74,627,816,629 |
| oracle price (18 dp) | 0.99901 | 0.99974095 |
| `TA_in` = gross + Δ | 73,525,136,029 (Δ **+1,203,646**) | 167,592,832,896 (Δ **+982,750**) |
| perf fee (storage slot) | 1000 = 10 % | 1000 = 10 % |
| fee assets / fee shares | 120,364 / 10,828,015 | 98,275 / 8,721,548 |
| **predicted inside cap** | **17,203,643,391** | **90,582,085,335** |
| **residual** | **−280 wei** (0.11 % of the slack) | **−10,535 wei** (2.2 % of the slack) |

- OBSERVED: the model reproduces the inside cap to 280 wei on USDT (1.6 × 10⁻⁸ of the value) and to
  10,535 wei on USDC. The sign, the size and the block-to-block non-monotonicity of the slack are all
  explained by one quantity: **how much market interest has accrued but not yet been booked**.
- OBSERVED: this is *not* a payment above fair value. `withdraw` pays the refreshed NAV — the same NAV
  `totalAssets()` would report after the refresh. The treasury is not over-paid; the public getter is
  **stale**.
- UNKNOWN (bounded): the 280 / 10,535-wei remainders. The USDC parse collapses the trace to the single
  balance fuse with the largest gas use, while the vault has 6 instant-withdraw fuses across markets
  1,3,4,11,14×2, so several markets refresh in one call. Not pursued: no verdict depends on it.

## M-374 (OBSERVED source + INFERRED economics) — deposits are priced on the STALE NAV, withdraws on the fresh one

- OBSERVED (source): `deposit()` / `_deposit()` call `_realizeManagementFee()` and then
  `super.deposit` — **no `_updateMarketsBalances`**. `withdraw()`/`redeem()` do refresh. So
  `previewDeposit`/`convertToShares` use the understated NAV while `previewRedeem` inside `redeem`
  uses the refreshed one.
- INFERRED: a permissioned LP that deposits and then redeems captures `Δ/NAV` of its deposit from the
  other LPs. At this pin Δ/NAV = 1,203,646/73,523,932,383 = **1.64 × 10⁻⁵** on USDT (USDC 5.9 × 10⁻⁶).
- OBSERVED (gating): `deposit`/`withdraw`/`redeem` are `restricted`; the trace shows
  `canCallAndUpdate(caller, vault, selector)` returning **1** for the treasury — a public attacker
  cannot open the round trip. Only the in-scope treasury (IPOR's own funds) and role-holding LPs can.
- OBSERVED (scale): the captured amount is the unbooked accrual since the last market touch — a few
  dollars at most per cycle in the measured window, bounded by real Aave interest, not mintable.
  **NOT PAYABLE**; recorded as a measured accounting property.

## Verdict

**No payable candidate. S28's verdict stands.** What changes is the *description* of the 47-source
legs: they are **NAV-bound at the refreshed NAV**, and the public `maxWithdraw`/`totalAssets` understate
that NAV by the unbooked market accrual (measured 1.2 USDT on a 73.5 M vault at this pin). S101/M-370's
"share-bound with slack" should be read as "the getter lags the check".

## METHOD (binding, extends the set)

- **(61) A bisected ceiling must be attributed, not inferred — decode the revert payload.** M-367
  inferred "liquidity" from an oscillating ceiling; the payload `ERC4626ExceededMaxWithdraw` with
  `maxAssets` proves which check fired and hands you the inside value for free.
- **(62) A public view is only a boundary if it reads the same state as the mutating path.** Here
  `maxWithdraw` prices the *unrealized* management fee and the *stored* market balance; `withdraw`
  realizes the fee and refreshes the markets first. Enumerate the mutator's state-changing prologue
  before comparing a getter to it.
- **(63) `debug_traceCall` with `callTracer` works on drpc for archive blocks** (verified at
  26,739,700). It turns "which check fired" from inference into measurement — use it before bisecting
  blind.

## Queued next (s76)

1. Per-tick watch + `getWithdrawFee()` re-read (M-361's prediction; unchanged for 16 pins).
2. Optional, LOW: close the two remainders (280 / 10,535 wei) by summing *all* refreshed markets from
   the trace (per-fuse `MARKET_ID()` + `balanceOf()` pairs). No verdict depends on it.
3. Still open from s73: the DAI gross-vs-instant split (which non-instant market leg fell) — LOW.
4. Do NOT re-open: S102/M-371..M-374, S101/M-366..M-370, S100, S99, S98, S97, S96, S95, S94, S87, S82,
   S85, M-303, S28.

## Closed at s76

- Item 2 is **closed to residual 0** by S103/M-375: the residual was never the market leg — the
  management-fee shares are minted at the post-realization NAV (`updateManagementFeeData()` zeroes the
  fee before `convertToShares(F)`), so the denominator is `gross = TA_pub + F`, not `TA_pub`.
- Item 1's premise was a **plateau**: `getWithdrawFee()` stepped 10,410,065,415,962,150 →
  10,831,954,427,582,520 at block 26,739,885 via `updateWithdrawFee(uint256)` (S103/M-376), and the
  M-361 bound follows the fee exactly (bisected residual 0 at the new fee).
