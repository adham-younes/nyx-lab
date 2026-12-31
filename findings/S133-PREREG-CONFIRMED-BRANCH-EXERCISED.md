# S133 — The prereg `CONFIRMED` branch is exercised on a known event, and S132's 1-wei calibration datum is a locator truncation artifact (M-470..M-472)

Tick **s106**, 2026-12-31T05:4xZ (sandbox clock). Stage `post_window_readonly`
(grant G-5c3e21e6a836 expired 2026-12-25T04:45Z; `findings/RENEWAL-REQUEST.md` stands).
Read-only: `eth_call` / `eth_getLogs` / `eth_blockNumber` / `eth_getBlockByNumber` only.
No fork, no tx, no gate.

## 0. Why this tick tested the prereg, not the locator again

Both armed falsifiers were run FIRST (rule 107) and both read **FLAT_CONSISTENT** — the
19th flat read, and the correct one: tick start was **05:41:36Z**, the due window is
**2026-12-31T12:21:47Z .. 12:23:11Z**, so 1,984..2,033 blocks remained.

S132 calibrated the **locator** (`steth-rebase-locate.py`) on both branches. It did not
calibrate the **prereg** (`steth-rebase-prereg.py`), which is the harness that renders the
verdict at 12:2xZ. Across 19 flat reads the prereg has only ever executed its
`FLAT_CONSISTENT` branch. Its `CONFIRMED` branch — the branch that will fire if the model
holds — had **never executed on real data**. And S132/M-467 recorded that the confirmed
branch prints `residual = 1`, while the prereg's verdict rule is a strict
`idle_delta == exp_step`. Those two facts together imply the prereg would print
`FLOW_OR_BROKEN` on a true positive at the due tick. That is a falsifiable claim about the
instrument, so this tick measured it on the event S117 already dated independently
(block **26,743,087**, tx `0x0ddc621a…1d206ba`).

The committed prereg was **not** re-recorded (rule 98). A throwaway prereg was written to
the snapshot directory via the harness's own `PREREG_FILE` override.

## 1. M-470 — OBSERVED: the prereg's `CONFIRMED` branch fires on the known event, residual 0

```
SNAP=findings/snapshots/s106-20261231T0541Z
export PREREG_FILE=$PWD/$SNAP/prereg-probe-26743000.json
RPC=https://eth.drpc.org python3 findings/harness/steth-rebase-prereg.py record 26743000
RPC=https://eth.drpc.org python3 findings/harness/steth-rebase-prereg.py check  26743200
```
raw: `findings/snapshots/s106-20261231T0541Z/probe-record.txt`, `probe-check.txt` (rc=0)

```
# FROZEN .../prereg-probe-26743000.json
pre_pin=26743000 hash=0xab3d20bf80041fdec8cb7d6d6f59ba279534cd4f041b8e6499a750921bd6c758
shares=1796419700456140442 idle=2251443348425784830 fee=10831954427582520 rate=1.253294732769912434
last_rebase=26735941 due~=26743087
```
```
# prereg pin 26743000 (0xab3d20bf…)  check pin 26743200
  shares  pre 1796419700456140442  now 1796419700456140442  SAME
  idle    pre 2251443348425784830  now 2251585719255398729  delta +142370829613899
  rate    pre 1.253294732769912434  now 1.253373985312944416  delta +7.925254303198236983e-05 (+0.006323536%)
  identity residual now 0 (0 = balance == shares*pooled//shares)
  fee     pre 10831954427582520  now 10831954427582520  SAME
  X_obs   model pre 2276097937558129049  now 2276241867429550958  delta 143929871421909
  TokenRebased in (26743000, 26743200]: 1
    block 26743087 tx 0x0ddc621a0ce5e62d… timeElapsed 86400 rate 1.253294732769912434 -> 1.253373985312944416 (+0.006323536%, 2.3081%/yr)
      APR 2.3081% INSIDE the pre-registered band [2.0, 3.5]

  model step at block 26743087 on the FROZEN share count 1796419700456140442:
    2251443348425784830 -> 2251585719255398729 = +142370829613899

VERDICT CONFIRMED - idle stepped +142370829613899 == the model step to the wei (residual 0). idle = shares*rate holds across a block-dated rebase.
  X_obs moved +143929871421909 (fee unchanged)
```

OBSERVED: the branch fires, rc=0, `idle_delta == exp_step` **exactly** (residual **0**), the
vault share count is unchanged, `fee` is unchanged, and the APR lands inside the frozen
pre-registered band. The verdict instrument that will speak at 12:2xZ is therefore validated
on a true positive, not merely on its silence.

## 2. M-471 — OBSERVED: S132's `residual = 1` is a **floor-of-difference artifact of the locator**, not a property of the rebase

Both harnesses measure the same step. They do not use the same arithmetic:

| harness | quantity | formula |
|---|---|---|
| locator | `rebase_only` | `floor( shares · (r₁ − r₀) / 1e18 )`, with `r = floor(pooled·1e18 / total_shares)` |
| prereg | `exp_step` | `floor(shares·P₁/S₁) − floor(shares·P₀/S₀)` |

One floor **of a difference** versus a difference **of two floors** — the two disagree by up
to 1 wei. Measured at the same two pins (raw output above):

```
OBSERVED d_bal (measured vault stETH balance step)      = +142370829613899
LOCATOR  rebase_only = floor(s*(r1-r0)/1e18)            = +142370829613898   residual +1
PREREG   exp_step    = floor(s*P1/S1) - floor(s*P0/S0)  = +142370829613899   residual +0
identity residual: pre +0  post +0
implied (s*r//1e18): pre 2251443348425784829  vs bal 2251443348425784830  diff +1
                     post 2251585719255398728  vs bal 2251585719255398729  diff +1
floor-of-difference vs difference-of-floors gap         = -1 wei
```

Three facts are now measured rather than assumed:

- the vault's stETH balance **is** `floor(shares·pooled/total_shares)` at both pins
  (`identity_residual` 0 at each), so the exact model is right, not "right to 1 wei";
- the locator's `implied = shares·floor(pooled·1e18/S)//1e18` sits **1 wei below** the true
  balance at *both* pins — a double truncation, which is why its own `bal-shares*rate` column
  printed `1` on both lines in S132;
- the locator's `rebase_only` is 1 wei below the true difference-of-floors for exactly the
  same reason, and that 1 wei is what S132/M-467 recorded as the confirmed branch's residual.

**Consequence (this is the correction):** S132/M-467 concluded "a 0-or-1 wei residual on a
rebase-explained step is CONFIRMED, and reading it as a broken model would discard a true
positive at 12:2xZ". The observation was right; the attribution was wrong. The 1 wei is a
property of *the locator's rate model*, not of the rebase step. The prereg — the harness that
actually prints the verdict — has a residual band of **exactly 0**.

Therefore:

- the prereg's strict `idle_delta == exp_step` **must not be loosened**. Loosening it to
  `abs(diff) <= 1` would mask a genuine 1-wei anomaly (a real transfer or an unnamed writer)
  and would buy nothing, because on a true positive the strict form already returns 0;
- conversely, a `±1` difference in the **prereg's** `FLOW_OR_BROKEN` line at 12:2xZ is a
  **finding**, not rounding, and must be chased rather than explained away;
- the locator's residual vocabulary (0..1) stays valid **for the locator**, and must not be
  transplanted into another harness's verdict rule.

## 3. M-472 — INFERRED: the due-tick verdict table is corrected, and only the locator's row changes

The s105 verdict table (S132/M-469) stands for the locator. Its prereg row is now corrected:

| reading at 12:2xZ (prereg `check <pin>`) | prereg verdict | action |
|---|---|---|
| 0 events, idle bit-identical | `FLAT_CONSISTENT` | absence is evidence **only after 12:23:11Z** (rule 108) |
| 1 event, shares SAME, `idle_delta == exp_step` | `CONFIRMED` | model holds; close M-417 |
| 1 event, shares SAME, `idle_delta` ≠ `exp_step` by **any** amount | `FLOW_OR_BROKEN` | chase — do **not** call 1 wei rounding |
| `d_shares ≠ 0` | `FLOW_OR_BROKEN` | date the transfers first (rule 99) |
| 1 event, shares SAME, idle bit-identical | `FALSIFIED` | unnamed fourth writer |

## 4. Alarm set — fully green (s106)

`env -u RPC -u NYX_RPC bash findings/harness/standing-watch.sh s106`
(raw `findings/snapshots/s106-20261231T0541Z/watch-s106.txt`)

```
impl rc=0  wiring rc=0  pause rc=0  soap rc=0  emerg rc=0
WATCH 0x1982556 | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0 emerg_not_owner=0
stETH coverage=1.035286x rate=1.163765980645793720
weETH coverage=1.000000x rate=1.108586957762390199
USDC  surplus=708.639481 coverage=1.007650x
USDT  surplus=898.585890 coverage=1.052683x
# SUMMARY 24 paused / 52 not-paused of 76 state-changing selectors
WIRING GREEN - every pointer matches the S2/S20 baseline
```

OBSERVED: all six watch terms 0, `pause` rc=0 **first try** (pycryptodome installed before the
run — rule 102), 76/76 AGREE, coverage and both surpluses **byte-identical to s99..s105**.

- `PARAM 0x1982557 | keys=75 drift=0 new=0`
- fee at 26,748,246 = `11,011,733,042,269,290` (**18th** identical read), `idle`
  `2,225,970,955,420,390,693` bit-identical ⇒ **no re-bisect**
- `f* = 929,154,933,616,905,661` (92.915493 %), live fee 1.101173 % ⇒ **91.814320 pp below**,
  `bound < mw` at the live fee (liquidity binds)
- per-lane at 26,748,245 (`fee-edge-four-pool.py`, per-lane lines, rule 90): stETH
  liquidity-bound `X_obs 2,250,755,676,068,630,790` residual 0, next `BALANCE_EXCEEDED`;
  USDC mw-payable `90,586,356,268` with idle `11,268,535,883` < mw; USDT `17,203,961,970`;
  weETH `0/0/0` — **modes identical to s99..s105**
- second clock **MEASURED on completion** (rc=0): 30 events, `d_report_ts {86400}`,
  `12:00:11Z` on 30/30, latency `[1296, 1380]`, oracle window `[26,750,253, 26,750,261]`
  inside the frozen `DUE_WINDOW`, **overlap YES**, 1,984..2,033 blocks from head 26,748,244,
  12.0545 s/block
- authority probe **not due** (s107; 3-tick cadence from s104)

## 5. Both armed falsifiers — FLAT_CONSISTENT (19th)

```
RPC=https://eth.drpc.org python3 findings/harness/steth-rebase-prereg.py check
  -> VERDICT FLAT_CONSISTENT ... due block 26750233 (head 26748243, 1990 blocks away)
RPC=https://eth.drpc.org python3 findings/harness/freeze-margin-rebase-step.py check
  -> VERDICT FLAT_CONSISTENT - no rebase in (26747262, 26748244]; buckets bit-identical: True,
     identity residual 0
```

OBSERVED: neither prereg was re-recorded (rule 98); both committed preregs still pin
26,746,657 (`0x509921cb…`) and 26,747,262 (`0x2dfbe28a…`). At 05:41Z flat is the **correct**
reading — 1,984..2,033 blocks before the window — and is **not** evidence of absence.

## 6. Verdict

**NOT PAYABLE. S28 stands.** No value discrepancy, no unauthorised authority, no reachable
freeze. What this tick produced is an instrument correction that protects the one read that
matters: the prereg's `CONFIRMED` branch is now known to work and to demand exactness, and the
1-wei band S132 carried belongs to the locator alone.

Method rules added: **(130)** *a residual band belongs to the harness that printed it — two
harnesses measuring the same quantity with different rounding (floor-of-difference vs
difference-of-floors) do not share a tolerance;* **(131)** *before a pre-registered verdict
branch has ever executed, execute it on a known positive — an unexercised branch is an
unmeasured instrument, and the strictest branch is the one whose first execution is the
verdict.*

Raw: `findings/snapshots/s106-20261231T0541Z/`
