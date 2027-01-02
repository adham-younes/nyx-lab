# S153 — the fee history is CLOSED: both remaining sub-spans measured by three lenses, and the seam between them checked to the wei

Tick s126, 2027-01-02T00:2xZ start (sandbox clock), head at start **26,760,954** (`0x19856fa` watch pin),
head at end **26,760,980** (`0x1985714`). Read-only (`eth_getLogs`, `eth_call`, `eth_getBlockByNumber`).
**No transaction was sent.** Stage `post_window_readonly` (grant `G-5c3e21e6a836` expired
2026-12-25T04:45Z; `findings/RENEWAL-REQUEST.md`).

Labels: **OBSERVED** = reproduced by the printed command; **INFERRED** = derived with the derivation
shown; **HYPOTHESIS** = not established; **UNKNOWN** = not measured.

**Result in one line.** The two fee sub-spans the brief has carried as **UNMEASURED since s115** are both
measured this tick, and neither is flat: `[26,600,000, 26,700,000]` holds **122 events = 61
`WithdrawFeeUpdated` + 61 `RequestFeeUpdated`** over **100.0000 %** of 100,000 blocks (`failed_chunks=0`),
which the value-bisect lens reproduces as **61 transitions on the same 61 blocks** (61/61 exact, 0
off-by-one); `[26,754,323, 26,755,319]` holds **0 events and 0 transitions** over 997 blocks at 100 %
coverage, endpoint `0.927177 %` at **both** ends. A third, independent `eth_call` lens confirms the
in-span maximum **2.178418 %** at block **26,639,938** and confirms the two spans **join without a seam**
(`26,699,999` = `26,700,000` = `1.014130 %`; `26,755,319` = `26,754,323` = `0.927177 %`). With the
earlier measured segments the withdraw-fee event ledger for `[23,617,599, 26,755,320]` now has **no
unscanned sub-span**: **807 = 458 + 256 + 61 + 32 + 0**. **NOT PAYABLE; S28 stands** — the fee is an
operator-held, role-gated parameter (`updateWithdrawFee` = `0xdaf635de`, S142/M-508) and nothing here is
reachable permissionlessly.

---

## 0. Environment and alarm set (complete this tick — `standing-watch` was NOT run at s125)

- **OBSERVED (environment)** — `python3 -c "import Crypto, requests"` → `ModuleNotFoundError: No module
  named 'Crypto'` at tick start (**10th** consecutive tick, s117..s126); installed
  (`pip install pycryptodome requests` → `Crypto 4.8.1`).
- **OBSERVED** — `bash findings/harness/standing-watch.sh s126` (not run at s125), five sub-probes all
  `rc=0`, snapshot `findings/snapshots/watch-s126-20270102T0022Z/`:

```
impl    rc=0
wiring  rc=0
pause   rc=0
soap    rc=0
emerg   rc=0
WATCH 0x19856fa | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0 emerg_not_owner=0
stETH supply=26.099860015917816652 float=0.025635320984763933 AM=31.437989281861597514 LP=30.391854343470447241 coverage=1.035265x rate=1.164445109090049659
weETH supply=0.438684912160995870 float=0.486320372188819783 AM=0.000000000000000000 LP=0.486320372188819783 coverage=1.000000x rate=1.108586957762390199
USDC  supply=70196.480104 float=2750.208094 AM=90603.520501 LP=92645.089114 surplus=708.639481 coverage=1.007649x
USDT  supply=12839.637171 float=751.222950 AM=17205.380151 LP=17058.017211 surplus=898.585890 coverage=1.052678x
# SUMMARY 24 paused / 52 not-paused of 76 state-changing selectors; 7 not present in impl compare set
WIRING GREEN - every pointer matches the S2/S20 baseline
```

  `impl_drift=0`, `wiring_drift=0`, `soap_nonzero=0`, `pause_disagree=0`, `emerg_not_owner=0`; pause
  matrix **24 / 52 of 76** unchanged; both legacy `surplus` invariants **byte-identical to s65..s124**
  (USDC `708.639481`, USDT `898.585890`).
- **OBSERVED (new state, not an alarm)** — the stETH `float` is **`0.025635320984763933`**, which is
  **not** the value the watch column has printed since s65 (`0.025633425915716737`): a **stETH rebase has
  occurred** between the last watch pin that read the float (s124, 26,755,501) and this one
  (26,760,954), and `rate` moved `1.163853…` → **`1.164445109090049659`** with it. This is a **positive
  state change**, not a probe failure: every alarm term is 0 and the surplus invariants are unchanged.
  Consequence for the book: every stETH-lane `mw`/`X_obs` number quoted from s109..s125 is **superseded**
  for forward comparison (rule 90: re-bisect the stETH bound only on a fee move — the fee did not move
  this tick, so the bound was **not** re-bisected; recorded as not measured).
- **OBSERVED** — `RPC=https://eth.drpc.org python3 findings/harness/param-watch.py` →
  `PARAM 0x19856fa | keys=75 drift=1 new=0`, the single drift being
  `withdrawManager.getWithdrawFee: 9271774321361920 -> 7596474129096220` — i.e. the **already-recorded**
  s125 move, still un-sealed in `param-baseline.json` (rule 180). No new key, no other drift.
- **OBSERVED** — `python3 findings/harness/fee-event-series.py` (advances the cursor) →
  `FEE-SERIES 26760955 | withdraw_fee_moves=0 | request_fee_moves=0 | last_withdraw_move=26760429 |
  window=[26760905, 26760955] | events=0` (`# RAW_LOGS 0 events`, `rc=0`). The live withdraw fee is
  **`7,596,474,129,096,220` = 0.759647 %**, **0 moves** in this window and **0** since 26,760,429
  (≥ 526 blocks).

## 1. The unit: close `(26,600,000, 26,700,000)` — 61 pairs, not flat

Command (log lens, `eth_getLogs` on the WithdrawManager, topic-filtered, adaptive chunk, dedupe by
`(tx, topic0)`):

```
python3 -u findings/harness/fee-span-census.py --from 26600000 --to 26700000 \
  --state findings/harness/fee-span-state-26600000-26700000.json
```

```
# [26600000, 26609999] events=10   # [26630000, 26639999] events=24   # [26660000, 26669999] events=6
# [26610000, 26619999] events=4    # [26640000, 26649999] events=28   # [26670000, 26679999] events=8
# [26620000, 26629999] events=6    # [26650000, 26659999] events=10   # [26680000, 26689999] events=14
#                                                                     # [26690000, 26699999] events=12
CENSUS manager=0xad88f84c152f9a65f71472235f9e8f3f63abee79 deploy=26600000 span=[26600000, 26699999] chunk=10000
COVERAGE blocks_answered=100000 of 100000 (100.0000%) failed_chunks=0
COUNTS total=122 {"RequestFeeUpdated": 61, "WithdrawFeeUpdated": 61}
VERDICT MEASURED | events=122 | elapsed=190s
```

- **OBSERVED** — **122** events over **100.0000 %** of the span, **0** failed chunks (rule 102: a failed
  range would have been printed as UNMEASURED, not as 0). Raw log with all 122 event rows (block, topic,
  tx hash): `findings/snapshots/s126-20270102T0023Z/fee-span-26600000-26700000.log`.

Second lens, independent of `eth_getLogs` (pins + recursive bisect on `getWithdrawFee()`):

```
RPC=https://eth.drpc.org python3 -u findings/harness/fee-span-census.py --mode value-bisect \
  --from 26600000 --to 26700000
```

```
VALUE-BISECT manager=0xad88…ee79 span=[26600000, 26699999] pins=5 pin=25000 calls=670
TRANSITIONS 61
  26604621 5606995135927940 -> 5822523580655140  (0.560700% -> 0.582252%)
  …
  26699088 10400972124052730 -> 10141296308158030  (1.040097% -> 1.014130%)
ENDPOINT 26699999 fee=10141296308158030 (1.014130%)
VERDICT MEASURED | transitions=61 over 100000 blocks at 25000-block pin resolution
```

- **OBSERVED** — **61** transitions against **61** events. Block-by-block comparison of the two lists
  (local `re` parse of both logs, no RPC):

```
log withdraw 61 log request 61 bisect 61
exact-block agreement 61 of 61 ; off-by-one 0
diffs []
```

- **OBSERVED (in-span range)** — the 61 transitions plus the span's opening value give 62 values:
  first **0.560700 %**, **min 0.560700 %**, **max 2.178418 %**, median **1.019992 %**, last
  **1.014130 %**; **42 up / 19 down** moves. The withdraw fee in this span is **operator-tuned noise
  around 1 %**, an order of magnitude above the live 0.759647 %.

Third lens (one `eth_call` per pin, nothing shared with either census):

```
python3 -c "... nav.sel('getWithdrawFee()') ... eth_call(WM, sel, block)"
26639937 15933968236579890 1.593397%
26639938 21784180759075580 2.178418%
26639939 21784180759075580 2.178418%
26700000 10141296308158030 1.014130%
```

- **OBSERVED** — the bisect maximum **2.178418 %** is real state at **26,639,938** (held at 26,639,939,
  so it is a set, not a one-block artefact of the bisect), and the **seam is closed**: the bisect's
  `ENDPOINT 26699999` equals the independent `eth_call` at **26,700,000** to the wei
  (`10,141,296,308,158,030`).

## 2. The unit, part 2: close `(26,754,323, 26,755,320)` — flat, by three lenses

```
python3 -u findings/harness/fee-span-census.py --from 26754323 --to 26755320
CENSUS manager=0xad88…ee79 deploy=26754323 span=[26754323, 26755319] chunk=10000
COVERAGE blocks_answered=997 of 997 (100.0000%) failed_chunks=0
COUNTS total=0 {}
VERDICT MEASURED | events=0 | elapsed=0s

RPC=https://eth.drpc.org python3 -u findings/harness/fee-span-census.py --mode value-bisect \
  --from 26754323 --to 26755320
VALUE-BISECT … span=[26754323, 26755319] pins=2 pin=25000 calls=2
TRANSITIONS 0
ENDPOINT 26755319 fee=9271774321361920 (0.927177%)
VERDICT MEASURED | transitions=0 over 997 blocks at 25000-block pin resolution
```

- **OBSERVED** — **0** events over **100.0000 %** of 997 blocks, **0** transitions, and the third lens
  reads `0.927177 %` at **26,754,323** *and* at **26,755,319** ⇒ flat, seam-free on both ends. This span
  is the only one where the two census lenses have equal resolution on a 1,000-block interval, and they
  agree exactly.

## 3. The ledger, and the one number it is now legal to quote

- **INFERRED (arithmetic over cited terms, no new claim)** — withdraw-fee events over
  `[23,617,599, 26,755,320]`:

  | segment | count | source |
  |---|---|---|
  | `[23,617,599, 26,400,000)` | 458 | S149/M-537 (log lens, 100 % coverage) |
  | `[26,400,000, 26,600,000)` | 256 | S149/M-537 (inherited, **not** re-measured this tick) |
  | `(26,600,000, 26,700,000)` | **61** | **this tick**, two lenses, 61/61 exact |
  | `[26,700,000, 26,754,323]` | 32 | S149/M-537 (inherited, **not** re-measured this tick) |
  | `(26,754,323, 26,755,320)` | **0** | **this tick**, two lenses + `eth_call` endpoints |
  | **total** | **807** | 458 + 256 + 61 + 32 + 0 |

  The claim is exactly: **the two sub-spans that S149 left unscanned are now measured, so the ledger has
  no unscanned segment between the manager's deploy block and 26,755,320**, and the total is **807** as
  the sum of the five terms above. Two of the five terms are **inherited citations** and are labelled as
  such; they were not re-scanned this tick and their boundaries are as S149 recorded them.

- **OBSERVED (not payable, recorded so it is not re-derived)** — the withdraw fee is operator-held and
  role-gated (`updateWithdrawFee` `0xdaf635de`, ALLOWED only to the protocol operator EOA `0x6d3b…e6e6`,
  reverting from `0x…dEaD` and from a plain EOA — S142/M-508 §, reproduced at s125: all 4 moves this
  window came from that EOA). A fee that reaches **2.178418 %** on this span and is **capped at 50 %**
  (S122 record correction) is an **admin-risk / economic-design** observation about a parameter the
  program's privileged-role exclusion covers. It is **not** a vulnerability and **not payable**; it is
  written down once, here, so future ticks do not re-discover it as a candidate.

## 4. Verdict

**NOT PAYABLE; S28 stands.** This tick produced no new reachable surface and no new value-moving path: it
closed a bookkeeping gap in the fee history (S149's last two unscanned sub-spans) with three independent
lenses and a seam check. Every fee value is a read of the out-of-scope WithdrawManager
`0xad88…ee79` / its in-scope wiring, and the only writer of the fee is the operator EOA.

Not measured this tick, recorded as **not measured** (never as flat): per-lane bound row at
`blockNumber-1`; `steth-mw-drift-slots.py` (the stETH bound was **not** re-bisected — the fee did not move,
rule 90, and the float change is recorded in §0 instead); the second clock; the preregs; the authority
probe (**next due s127**, 3-tick cadence).

## 5. Method rules added (binding, extends the set to 180)

- **(178) A percent is `fee / 1e16`, and a value range must be printed with its own divisor.** The first
  pass of the in-span range divided the 18-decimal fee by `1e14` and printed a maximum of **217.84 %** for
  a fee of **2.178418 %** — a number five orders of magnitude off its own per-event magnitudes is a
  **decode error**, not a finding (extends 174). It was caught before it reached this file, by re-deriving
  one value against a `cast`-equivalent `eth_call`.
- **(179) A history is "closed" only when the SEAM is checked, not when both sides are scanned.** Two
  adjacent spans scanned independently say nothing about the block that joins them: if span 1 ends at
  value `v` and span 2 starts at `v' != v`, a transition happened in the gap and neither lens can see it.
  This tick printed `26,699,999 = 26,700,000 = 1.014130 %` and `26,755,319 = 26,754,323 = 0.927177 %` from
  an `eth_call` lens independent of both censuses. Cheap (2 calls) and it is the only check that turns
  "both spans measured" into "the interval is covered".
- **(180) A baseline file that is not re-sealed turns the same known drift into a fresh `drift=1` every
  tick.** `param-watch.py` still compares against the pre-s125 fee, so its `drift=1` this tick is the
  **already-recorded** s125 move, not a new one. Quote drift as `(key, old, new)` and match it against the
  last recorded move **before** it is counted (rule 146 counts *moves*; an un-sealed baseline inflates
  the count).
