# S122 — the rebase tripwire has an EXACT clock, and it is not the block clock (s95)

tick s95 · 2026-12-31T02:0xZ (sandbox clock) · post-window READ-ONLY · pins 26,747,162 / 26,747,165 /
26,747,166 / 26,747,168 · no transaction, no gate call, `eth_call` / `eth_getLogs` /
`eth_getBlockByNumber` only

raw
- `findings/snapshots/s95-20261231T0203Z/prereg-check.txt` (armed falsifier)
- `findings/snapshots/s95-20261231T0203Z/oracle-clock.txt` (NEW: 30-day `reportTimestamp` census)
- `findings/snapshots/s95-20261231T0203Z/watch.txt`, `param.txt`, `fee.txt`, `fee-edge.txt`,
  `lanes.txt`, `authority.txt`
- `findings/snapshots/watch-s95-20261231T0203Z/` (per-selector sub-script output)

harness new: `findings/harness/lido-oracle-clock.py`

## 0. Why this measurement existed

The armed falsifier fires inside a **block** window that S121/M-430 widened to
`[26,750,228, 26,750,277]` by fitting 29 *block interval* intervals, and rule 105 says a window fitted
on the sample that motivated it is only a lower bound. Every number supporting that window came from
**block timestamps** — the observer's clock, not the protocol's. `TokenRebased` also carries Lido's own
`reportTimestamp` as its indexed first argument. That value is a chain fact that was never used in the
fit, so it is a free out-of-sample test of the whole cadence model.

## 1. OBSERVED — the armed falsifier is still FLAT_CONSISTENT, from the frozen pre-state

```bash
RPC=https://eth.drpc.org python3 findings/harness/steth-rebase-prereg.py check
#   shares  pre 1775983051750197739  now 1775983051750197739  SAME
#   idle    pre 2225970955420390693  now 2225970955420390693  delta +0
#   rate    pre 1.253373985312944416  now 1.253373985312944416  delta +0.000000000000000000e+00
#   identity residual now 0     fee pre 11011733042269290 now 11011733042269290 SAME
#   X_obs   model pre 2250755676068630790  now 2250755676068630790  delta 0
#   TokenRebased in (26746657, 26747162]: 0
VERDICT FLAT_CONSISTENT - no rebase in window, idle unchanged; due block ~26750233 (head 26747162, 3071 blocks away)
```

**M-432 (OBSERVED).** Check pin 26,747,162: shares / idle / rate / fee bit-identical to `pre_pin`
26,746,657, identity residual 0, zero `TokenRebased`. Flat epoch is now **2,694 blocks**
(26,744,468 → 26,747,162). The frozen prereg (`steth-rebase-prereg.json`, rule 98) was **not**
re-recorded. 3,066…3,115 blocks to the S121 window.

## 2. OBSERVED — the per-tick alarm set is green and every term executed (rule 102)

```bash
env -u RPC -u NYX_RPC bash findings/harness/standing-watch.sh s95
RPC=https://eth.drpc.org python3 findings/harness/param-watch.py
RPC=https://eth.drpc.org python3 findings/harness/fee-update-watch.py
RPC=https://eth.drpc.org python3 findings/harness/fee-edge-threshold.py
RPC=https://eth.drpc.org python3 findings/harness/fee-edge-four-pool.py 26747165
RPC=https://eth.drpc.org python3 findings/harness/withdraw-manager-authority.py 26747165
```

**M-433 (OBSERVED).**
- `WATCH 0x198211d | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0 emerg_not_owner=0`,
  all six sub-scripts `rc=0` (`pause rc=0` on the **first** try: 76 rows, 76 AGREE, 0 DISAGREE,
  **24 paused / 52 not-paused of 76** = the S23 partition), `WIRING GREEN`.
  Coverage unchanged: stETH 1.035286x, weETH 1.000000x, USDC surplus 708.639481, USDT 898.585890.
- `PARAM 0x198211e | keys=75 drift=0 new=0` (pin 26,747,166).
- fee `11,011,733,042,269,290` (**8th** identical read), `idle` bit-identical
  `2,225,970,955,420,390,693`, bound `2,250,755,676,068,630,790` ⇒ **no re-bisect**.
- `f* = 929,155,021,769,145,437` wad (**92.915502 %**) vs live **1.101173 %** = **91.814329 pp** below;
  no alarm. (The move vs s94 is entirely the `mw` term: `31,420,306,858,827,304,142` now vs
  `31,420,310,589,103,623,707`; fee and idle bit-identical.)
- per-lane at pin 26,747,165 — **modes identical to s89…s94**: stETH liquidity-bound (`X_obs`
  `2,250,755,676,068,630,790`, residual **0**, next step `BALANCE_EXCEEDED`); USDC mw-payable
  (`X_obs` `90,586,731,784`, idle `11,268,535,883`); USDT mw-payable (`17,204,033,271`, idle
  `11,111,648,450`); weETH `0/0/0` ⇒ rule 94: no alarm.
- **authority probe (due this tick, M-434) — UNCHANGED**: manager code **8,872 B**, three EIP-1967
  slots empty, `authority()` = `0xa3281cd6a4b7e4d324ba06be334861e867fa7238` (18,539 B),
  `getTargetFunctionRole(updateWithdrawFee)` = **902**, `getRoleAdmin(902)` = **100**,
  `getRoleGuardian(902)` = **2**, `getRoleGrantDelay(902)` = **0**, `getRoleGrantDelay(100)` = **0**,
  `canCall`+`hasRole` = `[1, 0]` for the setter EOA `0x6d3be3f8…e6e6` **only** (all other 7 probed
  callers `[0,0]`, incl. the manager EOA `0xb7be…3459` and `0x…DeaDBeef`), **9 of 28** `PUSH4`
  constants role-gated ⇒ no membership change ⇒ crawler **not** run.

## 3. NEW — OBSERVED: the rebase cadence is exact in the protocol's own clock (M-435)

```bash
RPC=https://eth.drpc.org LOG_RPC=https://rpc.mevblocker.io CHUNK=9000 \
  python3 findings/harness/lido-oracle-clock.py
# span [26,532,173, 26,747,173], 30 events, 29 intervals
#   block        block_utc            report_utc           latency_s  timeElapsed
#   26535231     2026-12-01T12:21:59Z  2026-12-01T12:00:11Z       1308        86400
#   26743087     2026-12-30T12:21:59Z  2026-12-30T12:00:11Z       1308        86400
# d_report_ts set      = [86400]  -> EXACT 86400
# timeElapsed set      = [86400]
# report time-of-day   = ['12:00:11Z']
# block latency band   = [1296, 1380] s (spread 84)
# NEXT report_ts       = 1798718411 (2026-12-31T12:00:11Z)
# NEXT block window    = 2026-12-31T12:21:47Z .. 2026-12-31T12:23:11Z
# NEXT block (oracle)  = [26750253, 26750261]  vs frozen DUE_WINDOW [26750228, 26750277]
# OVERLAP with frozen window: YES
```

Findings, all **OBSERVED** unless labelled:

1. `reportTimestamp` is **12:00:11Z on all 30 days** — identical to the second, and
   `report_ts(N) − report_ts(N−1) = 86,400` in **29/29** intervals with no exceptions. This is an
   integer identity, not a fitted band, so it cannot be an artefact of block-time drift.
2. **INFERRED (exact arithmetic).** `report_ts` is the last slot of a 7,200-slot frame:
   `(1798632011 − 1606824023) / 12 = 15,983,999 = 7,200·2,220 − 1`, so
   `report_ts(k) = 1,606,824,023 + (7,200k − 1)·12`. Next frame: `k = 2,221` →
   `1798718411` = **2026-12-31T12:00:11Z**. The 30-day census is exactly this formula.
3. **OBSERVED — the free quantity is the submission latency**, `block_ts − report_ts`, band
   **`[1296, 1380]` s, spread 84 s**, over 30 events. Every value in the set
   `{1296, 1308, 1320, 1332, 1344, 1356, 1380}` is a multiple of 12 ⇒ the latency is an integer number
   of **slots** (108…115), i.e. the oracle report lands 2–3 epochs after the reference slot. Mode
   `1308` s (12/30) — the same 12 events that land at wall clock 12:21:59Z.
4. **OBSERVED — out-of-sample agreement.** Projecting the oracle clock forward with that latency band
   and the span block time (12.05450 s/block) gives a due-block window `[26,750,253, 26,750,261]`,
   which lies **inside** S121's interval-fitted `[26,750,228, 26,750,277]` ⇒ the frozen window
   survives a test that never touched its fit. Rule 105 is satisfied for this window.

**M-436 (OBSERVED, the caveat that is itself a measurement).** The oracle clock is exact in *time* but
not in *block number*: the block offset from the last event is `(next_block_lo − last_block_ts)/bt`,
so the same wall-clock window maps to

| assumed block time | due block window (latency band `[1296, 1380]`) |
|---|---|
| 12.00 s/block (fast) | `[26,750,286, 26,750,293]` — **above** S121's upper bound |
| 12.0545 s/block (span average, this census) | `[26,750,253, 26,750,261]` |
| 12.087 s/block (measured over the last 20,000 blocks, M-431) | `[26,750,234, 26,750,241]` |
| 12.09 s/block (slow) | `[26,750,232, 26,750,239]` |

**This corrects the S121 bound in one direction and only one:** if block time stays at ~12.0 s the
rebase block falls **after** 26,750,277, so "no `TokenRebased` by 26,750,277" would *not* be evidence of
falsification — the frozen block window is a *sufficient* trigger, never a necessary one. The
**wall clock is the invariant; the block window is conditional on block time.** Therefore the primary
falsifier statement for s96..s98 is:

> the next `TokenRebased` lands at reference time **2026-12-31T12:00:11Z** and appears on chain between
> **12:21:47Z and 12:23:11Z**; a flat `idle` with zero `TokenRebased` before 12:21:47Z is
> `FLAT_CONSISTENT`, and only after 12:23:11Z does absence become evidence.

## 4. Verdict

**NOT PAYABLE. S28 stands.** This tick produced no new attack surface and closed none of the open
economic questions — it hardened the one armed falsifier so that a verdict taken at s96..s99 cannot be
an artefact of a fitted window. Nothing here touches an in-scope value path.

## 5. Method rules (binding, extends the set to 108)

**107.** **Anchor a periodic event on the clock the protocol itself writes, not on the observer's
block timestamps.** `TokenRebased.reportTimestamp` is identical to the second for 30 consecutive days
while the block timestamp wobbles by ±72 s; the wobble is the submission latency, which then becomes a
measurable band (here 108…115 slots). Two independent clocks that agree validate the window; if they
disagree, the cadence model is wrong — check that before calling an event "late".

**108.** **A block-number projection inherits the block-time assumption and must be quoted as
conditional.** The one oracle clock (fixed to the second) maps to `[26,750,286, 26,750,293]` at
12.00 s/block and `[26,750,232, 26,750,239]` at 12.09 s/block — a 54-block swing that dwarfs the
9-block latency band, and one that can place the event *outside* a window fitted from the recent past.
Quote the wall clock as the falsifier's primary statement and the block window as a secondary,
block-time-conditional estimate; a block window is a *sufficient* trigger for a verdict, never a
necessary one.
