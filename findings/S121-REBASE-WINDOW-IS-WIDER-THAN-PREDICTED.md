# S121 — the armed falsifier's due WINDOW is 4x wider than the 7-sample fit said (s94)

tick s94 · 2026-12-31T01:4xZ (sandbox clock) · post-window READ-ONLY · pins 26,747,055 / 26,747,063 /
26,747,086 / 26,747,096 · no transaction, no gate call, `eth_call` / `eth_getLogs` / `eth_getBlockByNumber` only

raw
- `findings/snapshots/s94-20261231T0141Z/prereg-check.txt` (armed falsifier, twice)
- `findings/snapshots/s94-20261231T0141Z/cadence-30d.txt` (30-day `TokenRebased` census)
- `findings/snapshots/s94-20261231T0141Z/blocktime-10k.txt` (block-time at 600 / 1k / 5k / 10k / 20k)
- `findings/snapshots/s94-20261231T0141Z/watch.txt`, `param.txt`, `fee.txt`, `fee-edge.txt`, `lanes.txt`

## 0. Why this measurement existed

s93 armed the stETH falsifier and then measured the cadence on **7 intervals**, publishing the due
block as a **window** `[26,750,228, 26,750,239]` (M-425). Seven samples cannot bound a random
variable: the next tick that reads a flat `idle` past 26,750,239 would have had to decide between
"late" and "fourth writer" using a bound fitted on the very data that motivated it. So this tick
re-measured the same statistic on **29 intervals** before any verdict depends on it.

## 1. OBSERVED — the armed falsifier is still FLAT_CONSISTENT, from the frozen pre-state

```bash
RPC=https://eth.drpc.org python3 findings/harness/steth-rebase-prereg.py check
# prereg pin 26746657 (0x509921cb7ba7451a573253f6b323e3764ddf72f6266925a0deb01d24c59714bf)  check pin 26747096
#   shares  pre 1775983051750197739  now 1775983051750197739  SAME
#   idle    pre 2225970955420390693  now 2225970955420390693  delta +0
#   rate    pre 1.253373985312944416  now 1.253373985312944416  delta +0.000000000000000000e+00
#   identity residual now 0
#   fee     pre 11011733042269290  now 11011733042269290  SAME
#   X_obs   model pre 2250755676068630790  now 2250755676068630790  delta 0
#   TokenRebased in (26746657, 26747096]: 0
# VERDICT FLAT_CONSISTENT
```

**M-428 (OBSERVED).** Run twice this tick (check pin `26,747,055`, then `26,747,096`): shares, `idle`,
rate and fee **bit-identical** to the frozen `pre_pin` 26,746,657, identity residual **0**, model delta
**0**, **zero** `TokenRebased`. The prereg JSON was **not** re-recorded (rule 98). The flat epoch now
spans 26,744,468 → 26,747,096 = **2,628 blocks** — still « the measured period, so rule 97 is intact.

## 2. OBSERVED — 30 days, 29 intervals: `timeElapsed` is still a constant 86,400 s

```bash
RPC=https://eth.drpc.org LOG_RPC=https://rpc.mevblocker.io CHUNK=9000 \
  python3 findings/harness/steth-rebase-cadence.py 26533000 26747086
```

```
# events 30, intervals 29 (2026-12-01T12:21:59Z .. 2026-12-30T12:21:59Z)
# timeElapsed_set = [86400]              <- 30 of 30 events
# d_blocks  min 7141  max 7190  spread 49
# d_seconds min 86328 max 86472 jitter 144
# span 207,856 blocks / 2,505,600 s  => mean block time 12.05450 s/block
# CADENCE TIME_DRIVEN | due_window_blocks=26750228..26750277
```

**M-429 (OBSERVED).** Over a month, **no** report is skipped or doubled: `timeElapsed == 86,400` in
**30/30** events, so the accrual period is fixed in *time* and no "two-day epoch" mode appeared in the
sample (UNKNOWN whether one is possible — nothing in 30 days shows it). The wall-clock spacing spans
only **86,328 … 86,472 s** (jitter **144 s**, i.e. ±72 s), while the **block** interval spans
**7,141 … 7,190**. Time-of-day clusters at `12:21:59Z` (12 of 30), with `12:21:47Z` (5), `12:22:11Z` (4),
`12:23:11Z` (4).

## 3. OBSERVED, refutation of my own s93 bound — M-425's window is TOO NARROW

**M-430 (OBSERVED).** M-425 published `[26,750,228, 26,750,239]` from 7 intervals (spread 11). On 29
intervals the same statistic is `[26,750,228, 26,750,277]` (spread **49**): the **lower** bound is
unchanged (7,141 recurs as the minimum) and the **upper** bound moves **+38 blocks ≈ +7.7 min**. So the
s93 number was a **lower bound on the window's width**, not the window.

The block count is not a separate random variable — it is the block time integrated over the fixed
86,400 s period, and the two extremes show it (INFERRED, arithmetic on OBSERVED values):

| event | d_blocks | d_seconds | implied mean block time |
|---|---|---|---|
| 26,635,672 (2026-12-15T12:21:59Z) | **7,190** | 86,412 | 86,412 / 7,190 = **12.01836 s** |
| 26,707,345 (2026-12-25T12:21:59Z) | **7,141** | 86,400 | 86,400 / 7,141 = **12.09915 s** |

Wall-clock projection of the corrected window (OBSERVED head 26,747,086 @ 2026-12-31T01:47:47Z,
3,142 … 3,191 blocks away): at the 30-day mean 12.0545 s/block → **2026-12-31T12:19:02Z … 12:28:52Z**;
at the recent 20,000-block mean 12.08700 s/block → **12:20:44Z … 12:30:36Z**. Combined statement:
the next `TokenRebased` is due in blocks **26,750,228 … 26,750,277** ≈ **2026-12-31T12:19Z … 12:31Z**.

**This does not weaken the falsifier** (M-420 rule unchanged): `FALSIFIED` still requires a
`TokenRebased` to **exist** with `shares` unchanged and `idle` bit-identical; a flat read with **zero**
`TokenRebased` is `FLAT_CONSISTENT` by construction. What it removes is the opposite error — treating a
flat read at block 26,750,240 (inside the true window) as "late". The harness now prints the window,
not just the mode:

```bash
RPC=https://eth.drpc.org python3 findings/harness/steth-rebase-prereg.py check
#   due block 26750233 is the MODE; the measured due WINDOW is [26750228, 26750277]
#   (S121/M-430: 29 intervals, block spread 49) ... Flat inside the window with zero TokenRebased is
#   FLAT_CONSISTENT, never 'late'.
```
(minimal edit: `DUE_WINDOW` constant + one printed line; the frozen `steth-rebase-prereg.json` untouched.)

## 4. OBSERVED — the per-tick alarm set is green and every term executed (rule 102)

```bash
env -u RPC -u NYX_RPC bash findings/harness/standing-watch.sh s94
RPC=https://eth.drpc.org python3 findings/harness/param-watch.py
RPC=https://eth.drpc.org python3 findings/harness/fee-update-watch.py
RPC=https://eth.drpc.org python3 findings/harness/fee-edge-threshold.py
RPC=https://eth.drpc.org python3 findings/harness/fee-edge-four-pool.py 26747063
```

**M-431 (OBSERVED).**
- `WATCH 0x19820b2 | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0 emerg_not_owner=0`,
  all six sub-scripts `rc=0` (`pause rc=0` on the **first** try: 76 rows, 76 AGREE, 0 DISAGREE,
  **24 paused / 52 not-paused** = the S23 partition), `WIRING GREEN`; coverage byte-identical to
  s65…s93 (USDC surplus 708.639481 / USDT 898.585890).
- `PARAM 0x19820b3 | keys=75 drift=0 new=0`.
- fee `11,011,733,042,269,290` (**7th** identical read), `idle` bit-identical
  `2,225,970,955,420,390,693`, bound `2,250,755,676,068,630,790` ⇒ **no re-bisect**.
- `f* = 929,155,030,584,357,349` wad (**92.915503 %**) vs live **1.101173 %** = **91.814330 pp** below
  (the 8.2e9-wad move vs s93 is the `mw` term `31,420,310,589,103,623,707`; fee and idle are
  bit-identical) ⇒ no alarm.
- per-lane at pin 26,747,063 — **modes identical to s89…s93**: stETH liquidity-bound (`X_obs`
  `2,250,755,676,068,630,790`, residual **0**, next step fails `BALANCE_EXCEEDED`); USDC mw-payable
  (`X_obs` `90,586,767,645`, idle `11,268,535,883`); USDT mw-payable (`17,204,040,081`, idle
  `11,111,648,450`); weETH `0/0/0` ⇒ rule 94: no alarm.
- block time, independent of the events: **12.08700 s/block** over 20,000 blocks and 12.04000 over the
  last 600, vs M-424's 12.08947 over 50,027 (**0.02 %** apart) ⇒ the wall-clock mapping in §3 stands.
- authority probe **not due** (s92 unchanged, next s95); freeze class stays CLOSED (S32 + S113).

## 5. TRAP (OBSERVED, this tick)

**M-431b.** An ad-hoc `eth_blockNumber` to drpc from a bare `urllib` request returned **HTTP 403**, and
the failed read left `HEAD=""` so `fee-edge-four-pool.py -1` then returned **HTTP 400** — two green-
looking failures in one command. The harnesses set `user-agent: curl/8.5.0`; the ad-hoc probe did not.
Rule 106 below.

## 6. Verdict

**NOT PAYABLE. S28 stands.** No new class was opened: this tick **narrowed the uncertainty of the one
armed test** and refuted my own 7-sample bound before it could produce a wrong verdict. Nothing here
touches the in-scope value paths, the freeze class, or the economics already reproduced in S108…S110.

## 7. Method rules (binding, extends the set to 106)

**105.** **A window fitted on the same N intervals that motivated it is a LOWER BOUND on its own
width — re-measure out of sample before the bound is used to call an event "late".** 7 intervals gave
`[7,141, 7,152]`; 29 intervals gave `[7,141, 7,190]`, i.e. +38 blocks of headroom on the upper side
only. The failure mode is asymmetric: too-narrow windows manufacture "late", too-wide windows only
delay a verdict — so widen first, and never fit the window and the verdict on the same sample.

**106.** **An ad-hoc RPC probe without the harness's `user-agent` is UNMEASURED, not a chain fact, and
a failed head read must ABORT the pin, not become `block − 1`.** drpc answered **403** to a bare
`urllib` request and **400** to the resulting `-1` pin in the same command (M-431b); both looked like
data. Reuse the harness's request shape, and assert the head is an int before deriving any pin.
