# S101 — USDT is share-bound, not liquidity-bound (291 pins / 89,700 blocks, zero failures); USDC fails 27/123 pins in the same window

Tick `s74`, 2026-12-30T01:0xZ (sandbox clock). Stage `post_window_readonly` (grant expired 2026-12-25T04:45Z).
Read-only: `eth_call` only. **No transaction, no fork, no gate operation.**
Head during the tick: 26,739,716 → 26,739,779. RPC `https://eth.drpc.org` (archive `eth_call` verified back to
26,600,000 — far deeper than the ~5,500 blocks assumed in the brief).
Harness: `findings/harness/usdt-pay-scan.py` (new — `scan` / `pins` / `cross` / `ceiling` modes).
Raw: `findings/snapshots/s74-20261230T0103Z/` (`usdt-scan.raw`, `usdt-pins.raw`, `usdc-pins.raw`,
`usdt-deep.raw`, `usdt-ceiling.raw`, `usdt-ceiling-trend.raw`, `usdt-composition.raw`, `usdc-control.raw`,
`fee-and-steth.raw`).

Per-tick watch (`env -u RPC -u NYX_RPC bash findings/harness/standing-watch.sh s74`):

```
WATCH 0x1980404 | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0 emerg_not_owner=0
# SUMMARY 24 paused / 52 not-paused of 76 state-changing selectors; 7 not present in impl compare set
WIRING GREEN - every pointer matches the S2/S20 baseline
```

Coverage byte-identical to s65–s73 (stETH 1.035293x, weETH 1.000000x, USDC surplus 708.639481, USDT 898.585890).
`pycryptodome` installed first (twelfth tick in a row). Per-tick fee read: `getWithdrawFee()` =
**10,410,065,415,962,150** (unchanged since M-356), stETH `idle` = **2,251,443,348,425,784,830** (bit-identical),
`ceil(idle/(1−fee))` = **2,275,127,575,314,467,793** = M-361's value ⇒ fee did not move, no re-bisect needed.

## M-366 (OBSERVED) — USDT paid its own `maxWithdraw` at 291/291 pins over 89,700 blocks

Question (queued item (b), M-357 class): is the USDT vault a *wall*, or only a snapshot that happened to be
payable at the two pins S99 tried? Test: at each pin, read `maxWithdraw(treasury)` **at that block** and call
`withdraw(mw, treasury, treasury)` from the treasury at that block (moving threshold = the vault's own claim).

| run | pins | blocks | step | fails |
|---|---|---|---|---|
| `scan` head window | 95 | 26,735,000 – 26,739,700 | 50 | **0** |
| `pins` M-357 window (grid + M-357's exact pins) | 123 | 26,733,700 – 26,739,700 | 50 | **0** |
| `scan` deep | 180 | 26,650,000 – 26,739,700 | 500 | **0** |
| union (distinct) | **291** | **26,650,000 – 26,739,700 (89,700 blocks ≈ 12.5 d)** | – | **0** |

- OBSERVED: zero failures in 291 pins. `idle` was **never** ≥ `maxWithdraw` (0/291 pins), so every one of the
  291 successes required the vault to draw on the third-party market liquidity behind its fuses. The pull
  `maxWithdraw − idle` is nearly constant: min **6,084,989,973** wei-USDT (26,662,500), max **6,091,843,735**
  (26,738,150) — a 0.11 % spread over 12.5 days. Sample: 26,650,000 → idle 11,110,307,971, mw 17,195,577,648;
  26,739,700 → idle 11,111,648,450, mw 17,203,389,920.
- INFERRED: on USDT the binding constraint is **not** liquidity. The share-value claim has been payable at
  every sampled block for ~12.5 days, with the market leg always holding enough.

## M-367 (OBSERVED) — the USDT true pay-ceiling is *above* `maxWithdraw` at all 8 pins (share-bound, slack non-monotone)

`maxWithdraw` is only a meaningful test if it is the boundary. Bisect the **true** ceiling (`ceiling` mode,
width-1, `hi = 4·maxWithdraw` verified to fail):

| block | `maxWithdraw` | true ceiling | slack (wei) | first bad |
|---|---|---|---|---|
| 26,650,000 | 17,195,577,648 | 17,196,184,820 | 607,172 | 17,196,184,821 |
| 26,660,000 | 17,196,275,570 | 17,196,801,532 | 525,962 | 17,196,801,533 |
| 26,680,000 | 17,197,469,353 | 17,198,388,635 | 919,282 | 17,198,388,636 |
| 26,700,000 | 17,199,358,955 | 17,200,067,114 | 708,159 | 17,200,067,115 |
| 26,720,000 | 17,201,320,281 | 17,201,840,377 | 520,096 | 17,201,840,378 |
| 26,730,000 | 17,201,776,153 | 17,202,748,420 | 972,267 | 17,202,748,421 |
| 26,736,000 | 17,202,505,028 | 17,203,298,611 | 793,583 | 17,203,298,612 |
| 26,739,700 | 17,203,389,920 | 17,203,643,671 | **253,751** | 17,203,643,672 |

- OBSERVED: `withdraw` succeeds **above** `maxWithdraw` at every pin, slack **253,751 – 972,267 wei**
  (0.25 – 0.97 USDT), and the slack is **non-monotone** (607k → 526k → 919k → 708k → 520k → 972k → 794k → 254k).
  There is no trend to extrapolate — the last pin is a local minimum, not a decay.
- OBSERVED: `ceiling − idle` = 6,085,876,849 (26,650,000) and 6,091,995,221 (26,739,700), i.e. the ceiling is
  bounded by **market liquidity** (idle + what the fuses can serve), not by the treasury's share balance. That
  market liquidity **exceeds** the share-value claim (`maxWithdraw − idle`) by exactly the slack above.
- INFERRED: the USDT vault is **share-bound with headroom**; USDC and DAI are **liquidity-bound** (their
  ceilings fall below `maxWithdraw`). The oscillating slack has the same shape as the USDC flip (a third-party
  position moving), but on USDT it sits far above the requirement, so it never becomes a wall.
- UNKNOWN: whether `withdraw > maxWithdraw` is an ERC-4626 spec deviation in this build or a rounding-direction
  artefact. It is pool-favourable to nobody (it pays out real assets against real shares); recorded as a
  measured property, not a claim of a vulnerability. **Not payable.**

## M-368 (OBSERVED) — the same harness reproduces M-357 on USDC in the same window, and the flip is market-side

Same 123 pins, USDC vault (`0x43Ee…7cA2`, treasury `0x1370…7Dc9`), moving threshold:

```
False 26,733,700 – 26,733,800      (4 pins)
True  26,733,850 – 26,738,150
False 26,738,200 – 26,739,300      (23 pins)
True  26,739,350 – 26,739,700
```

- OBSERVED: **27/123 pins fail** — M-357's exact pins reproduce: REVERT at 26,733,767, OK at 26,733,900,
  REVERT at 26,738,700 and 26,739,300, OK at 26,739,438. Two ticks and ~250 blocks after S98, the oscillation
  is still there, and the USDT null result is therefore a **controlled** null result (same code path, same
  harness, same pins, same RPC).
- OBSERVED: across the False→True flip 26,733,800 → 26,733,850 the pull is continuous
  (79,309,491,086 → 79,310,351,163, **+860,077 wei**) while payability flips ⇒ the binding term is market
  liquidity, not share value or idle. Corroborates M-362's named fuse call; no new cause is claimed.

## M-369 (OBSERVED) — USDT vault composition 89,700 blocks apart: the M-074 identity holds and net assets *rise*

`usdt-composition.raw` (vault `0xAbAb…8E3e`, treasury `0x28BC…b687`):

| quantity | 26,650,000 | 26,739,700 | Δ |
|---|---|---|---|
| `idle` (USDT.balanceOf(vault)) | 11,110,307,971 | 11,111,648,450 | +1,340,479 |
| `totalAssets()` | 73,454,405,684 | 73,514,541,576 | **+60,135,892** |
| `totalSupply()` | 6,611,111,401,045 | 6,613,519,161,676 | +2,407,760,631 |
| `getUnrealizedManagementFee()` | 4,307,453 | 9,390,807 | +5,083,354 |
| `balanceOf(treasury)` | 1,547,652,293,674 | 1,547,652,293,674 | **0 (bit-identical)** |
| `maxWithdraw(treasury)` | 17,195,577,648 | 17,203,389,920 | +7,812,272 |
| `convertToAssets(balanceOf(treasury))` | 17,195,577,648 | 17,203,389,920 | +7,812,272 |
| gap `convertToAssets − maxWithdraw` | **0** | **0** | – |

- OBSERVED: the S24/M-074 identity (`maxWithdraw == convertToAssets(balanceOf(treasury))`) holds to **0 wei**
  on the USDT vault 89,700 blocks apart (S98 re-derived it on four pools 34,372 blocks apart).
- OBSERVED: Δ(net `totalAssets − fee`) = **+55,052,538** and Δ(fee) = **+5,083,354** — both **positive**, the
  opposite sign to DAI (M-365: Δnet = −Δfee exactly). INFERRED: the USDT market leg yields more than the
  management fee, so the vault's NAV per share rises.
- UNKNOWN: `totalSupply` grew (+2,407,760,631 shares) while `balanceOf(treasury)` is bit-identical ⇒ an LP
  deposited during the window, so part of Δ`totalAssets` is inflow. The yield/inflow split is **not** measured
  here and no rate is claimed.

## M-370 (OBSERVED) — the "pays above maxWithdraw" slack is build-wide, and the two liquidity-bound pools reproduce their slopes at a new pin

One `ceiling` bisection per pool at the same pin (26,739,700), `usdt-pay-scan.py ceiling <POOL> 26739700`
(raw `ceiling-cross-pool.raw`):

| pool | `maxWithdraw(treasury)` | true ceiling | slack | reading |
|---|---|---|---|---|
| USDC | 90,581,607,286 | 90,582,095,870 | **+488,584** | pays **above** its claim (this is a paying pin) |
| USDT | 17,203,389,920 | 17,203,643,671 | **+253,751** | pays **above** its claim |
| DAI | 6,214,557,847,520,775,848,691 | 2,634,863,864,097,558,747,713 | **−3,579,693,983,423,217,100,978** | 0.423982x — liquidity-bound |
| stETH | 31,413,697,947,925,237,180 | 2,275,127,575,314,467,793 | **−29,138,570,372,610,769,387** | 0.072434x — fee/liquidity-bound |

- OBSERVED: both 47-source pools (USDC, USDT) accept `withdraw` slightly **above** `maxWithdraw`
  (+488,584 / +253,751 wei) ⇒ the M-367 slack is a **build-wide property of the 47-source AM vault**, not a
  USDT peculiarity. The 65-source stETH build and the DAI vault are bounded **below** their claim.
- OBSERVED (independent reproduction of M-363): DAI ceiling at 26,739,700 = 2,634,863,864,097,558,747,713 vs
  M-363's 2,634,863,864,097,347,883,173 at 26,739,610 ⇒ **+210,864,540 wei over 90 blocks = 2,342,939
  wei/block**, against M-363's 2,339,505.8 wei/block (0.15 % apart). The slope survives a new pin.
- OBSERVED (third reproduction of M-361): stETH ceiling = **2,275,127,575,314,467,793** — identical to the
  value at the same fee in S99 and to `ceil(idle/(1−fee))` computed this tick ⇒ the stETH wall has not moved.
- INFERRED: the correct taxonomy of the four AM legs is now measured, not assumed: **share-bound with slack**
  (USDC, USDT — never a wall unless market liquidity falls below the claim) vs **liquidity-bound below the
  claim** (DAI at 0.423982x, stETH at the fee wall). Payability of every leg remains **fair value** on success
  (S28 §4 unchanged).

## METHOD (binding, extends the set)

- **(59) A "the vault paid X" test is only a wall test if X is the actual boundary — bisect the true ceiling
  once.** `maxWithdraw` is *not* tight on USDT (slack up to 972,267 wei), yet the test is still valid because
  the failure mode (liquidity shortfall) would appear far below `maxWithdraw`, as it does on USDC. State the
  slack; do not assume the getter is the boundary (M-367).
- **(60) A null result is only reportable with a positive control in the same window.** USDT 0/291 means
  something because USDC failed 27/123 on the same pins with the same harness and RPC (M-366 vs M-368).

## Queued next (s75)

1. Per-tick watch + `getWithdrawFee()` re-read (unchanged this tick; if it moves, re-bisect the stETH bound
   and require residual 0 against `ceil(idle/(1−fee))` — M-361's falsifiable prediction).
2. ~~The `withdraw > maxWithdraw` slack on USDC/DAI~~ — **CLOSED this tick by M-370**: the slack is build-wide
   on the 47-source vault (USDC +488,584, USDT +253,751) and absent on the two liquidity-bound legs. What is
   left of the UNKNOWN in M-367 is only *why* (share rounding direction vs an explicit tolerance) — a static
   pass on the deployed-era `withdraw` path, low priority, no payability impact.
3. Still open from s73: the DAI gross-vs-instant split (which non-instant market leg fell) — LOW, only if a
   decision needs it.
4. Do NOT re-open: S101/M-366..M-370, S100/M-363..365, S99/M-360..362, S98/M-355..359, S97, S96, S95, S94,
   S87, S82, S85, M-303, S28.
