# S161 — the second clock, re-measured after 19 ticks: the ORACLE frame is exact (29/29 = 86,400 s) but the BLOCK window is only good to ±41 blocks — the latency band's lower edge moved (1296 → 1284 s) and the 9-block window the band implies is 4× too narrow

tick s134 · 2027-01-02T03:0xZ (sandbox clock) · post-window **READ-ONLY** · span
`[26,546,745, 26,761,745]` (207,796 blocks, 30 `TokenRebased` events) + a 31,745-block recheck span ·
`eth_getLogs` (mevblocker) + `eth_getBlockByNumber` / `eth_call` / `eth_getCode` (drpc) only ·
**no transaction, no fork, no gate call**

raw
- `findings/snapshots/s134-20270102T0302Z/oracle-clock.txt` (45 lines, rc=0, full 215k-block census)
- `findings/snapshots/s134-20270102T0302Z/oracle-clock-analysis.txt` (offline decomposition, no RPC)
- `findings/snapshots/s134-20270102T0302Z/oracle-clock-recheck.txt` (patched-instrument recheck, rc=0)
- `findings/snapshots/s134-20270102T0302Z/standing-watch.log`, `param-watch.txt`, `fee-series.txt` (alarm set)

harness new: `findings/harness/oracle-clock-analyze.py <oracle-clock.txt> [expect_s]` — reads a committed
snapshot and separates the two clocks (latency quantization, per-interval block gaps, next window under
span-average vs last-interval block time, and the **out-of-sample block-prediction error**). Reproduces from
the saved file alone.

harness patched: `findings/harness/lido-oracle-clock.py` — the frozen `DUE_WINDOW` constant is no longer
compared against unless the window is passed explicitly on the command line (see §5).

```
python3 findings/harness/lido-oracle-clock.py            # or: [lo hi [due_lo due_hi]]
python3 findings/harness/oracle-clock-analyze.py findings/snapshots/s134-20270102T0302Z/oracle-clock.txt
```

## 0. Why this measurement existed (the class, named before it was measured — rule 126)

The brief carries one standing debit that outlived every hypothesis: **the second clock had not been re-run
since s115 — 19 ticks**, which made it the largest unmeasured item in the record after M-583 closed the last
open question. Its own history also warned why it matters: at s127 the same harness had to be killed and
re-run bounded, and the record's rule 102 says a hung or empty run is `UNMEASURED`, never flat.

**Class C-134 (named before measuring):** *the rebase clock is two clocks, and only one of them is exact.*
Route (i): the **oracle frame** — `TokenRebased` carries Lido's `reportTimestamp` as an indexed topic, so
consecutive values are an integer test, not a fit. Route (ii): **block production** — the block number in
which that timestamp lands, which is a different random process with its own drift. Route (iii): the
**latency band** (`block_ts − report_ts`), a sample statistic that the record has been quoting as a law.
Route (iv): the **projection** — a block window for the next event, which is a function of (ii) and of the
block-time estimator chosen. A claim about the next event's block is only as good as the worst of these, and
the record has never measured (iv) out of sample.

## 1. OBSERVED — the frame is exact, 29/29 intervals, no fit involved

`findings/harness/lido-oracle-clock.py` (bounded `timeout 420`, unbuffered, backgrounded and polled — it
completed, rc=0, 45 lines; **MEASURED on completion**, never read while the process was alive):

```
# events=30 intervals=29
# d_report_ts set      = [86400]  -> EXACT 86400
# timeElapsed set      = [86400]
# report time-of-day   = ['12:00:11Z']
# block latency band   = [1284, 1380] s (spread 96)
```

- 30 events over `[26,549,581, 26,757,377]`, i.e. 2026-12-03T12:21:47Z .. 2027-01-01T12:21:35Z.
- **29 of 29** consecutive `reportTimestamp` differences are exactly **86,400 s**; the log's own
  `timeElapsed` field is 86,400 on **30/30**; the report time-of-day is **12:00:11Z on 30/30**.
  ⇒ the daily frame is an integer cadence, and `next_report_ts = 1,798,891,211` = **2027-01-02T12:00:11Z**
  is known to the second without any block input.

## 2. OBSERVED — the latency band's lower edge MOVED: 1296 → 1284 s (one slot). The recorded band was sample-limited.

The record quotes the band as **[1296, 1380]** (S127, S143, S145, S149 — the s109-era read). Today, on a
sample that includes the 2027-01-01 event:

`findings/harness/oracle-clock-analyze.py` (offline, no RPC):

```
# latency set (sorted) = [1284, 1296, 1308, 1320, 1332, 1344, 1356, 1380]
# latency histogram = [(1284, 1), (1296, 5), (1308, 11), (1320, 4), (1332, 2), (1344, 1), (1356, 2), (1380, 4)]
# latency mod 12 = [0] (0 => every event block is slot-aligned to report_ts)
# latency in slots = [107, 108, 109, 110, 111, 112, 113, 115]
```

- **1284 s is the first observation below 1296 in 30 events**, and it is the newest event
  (block 26,757,377, 2027-01-01, `block_ts` 12:21:35Z — also the earliest block *clock time* in the sample).
  The old band was therefore a **sample statistic that had not yet seen its own minimum**, which is the same
  failure mode rule 105 describes for block-fitted windows, one level up.
- Every latency is ≡ 0 mod 12 and lands on `107..113, 115` slots: the event block is always **slot-aligned to
  `report_ts`**, so the natural unit of the band is a slot, not a second (114 slots is the one gap in 107..115).
- Consequence for the record: the band must be quoted **with the sample size that produced it**; a 30-event
  band is a fact about 30 events, and the next event can move an edge by one slot at a time.

## 3. OBSERVED — the block leg is where the imprecision lives: out-of-sample error mean 11.0 / max 41 blocks

Same offline run, fitting two naive estimators on intervals **strictly before** the one they predict (27
predictions, no look-ahead):

```
# block gap: min=7141 max=7190 mean=7165.38 median=7170 n=29
# block time span  = 12.05798 s/block (207796 blocks)
# block time last  = 12.08899 s/block (7147 blocks)
# persistence   |err| mean=11.04 max=41 blocks over 27 predictions
# running-mean  |err| mean=15.48 max=36 blocks over 27 predictions
```

- The band's **spread of 96 s is 8 slots ≈ 9 blocks** — and the block in which the next event actually landed
  was, out of sample, missed by an average of **11.04 blocks (persistence)** and as badly as **41 blocks**.
- ⇒ **a "due block window" of the width the latency band implies is ~4× too narrow.** A prereg that fires on
  such a window is miscalibrated at both edges regardless of how exact the time frame is. The s118/M-430
  window `[26,750,228, 26,750,277]` was **50 blocks wide** (the actual event, 26,750,230, sat 2 blocks above
  the low edge) — wide enough by construction, not by the latency argument the record attributed to it.

## 4. OBSERVED — three projections of the next event, and they are mutually DISJOINT

Next `report_ts` 2027-01-02T12:00:11Z, translated into blocks by three estimators measured this tick:

| estimator | block time | next block window | source |
|---|---|---|---|
| span average (207,796 blocks) | 12.05798 s/block | **[26,764,542, 26,764,551]** | `oracle-clock.txt` (`NEXT block (oracle)`) |
| last interval (7,147 blocks) | 12.08899 s/block | **[26,764,524, 26,764,532]** | `oracle-clock-analyze.py` |
| last 4 events (31,745 blocks) | 12.09069 s/block | **[26,764,522, 26,764,525]** | `oracle-clock-recheck.txt` |

The span-average window and the recent-block-time windows **do not overlap** (17 blocks apart). The time form
— the only form the frame licenses — is **2027-01-02T12:21:35Z .. 2027-01-02T12:23:11Z**. An estimator-
independent statement is therefore available and is the one to quote from now on: *the next rebase is due at
12:00:11Z ± the latency band in TIME, ± ~45 blocks in BLOCK space.* **INFERRED:** any block-window alarm
narrower than ~±45 blocks is an artefact of the block-time estimator, not of the oracle.

## 5. OBSERVED — an instrument defect found and fixed: a stale frozen window was printing a false disagreement

The unpatched harness printed:

```
# NEXT block (oracle)  = [26764542, 26764551]  vs frozen DUE_WINDOW [26750228, 26750277]
# OVERLAP with frozen window: NO - independent signal disagrees
# blocks to window     = -11517 .. -11468 from head 26761745
```

`DUE_WINDOW` is the **s118/M-430 prereg window**, closed on 2026-12-31 (the event fired at 26,750,230). The
line *"independent signal disagrees"* is not a disagreement between two clocks: it is a comparison against a
window **11,517 blocks in the past**. Read literally it would have been recorded as a falsification of M-430 —
a false alarm generated by a constant, not by the chain. Patched: the window is compared only when passed as
`argv[3] argv[4]` **and** still ahead of head; otherwise the harness prints `(no frozen window passed - NOT
COMPARED)` or `STALE (window ended N blocks before head) - NOT COMPARED`, and `overlap` is `null` in the
`#JSON` line. The recheck below validates the patch on a live census (rc=0, 4 events, 3 intervals):

```
# NEXT block (oracle)  = [26764522, 26764525]  (no frozen window passed - NOT COMPARED)
```

## 6. OBSERVED — two independent lenses agree that the last rebase is block 26,757,377 (and none since)

- **log lens:** the last `TokenRebased` in a 207,796-block census is block **26,757,377**,
  `report_ts` 2027-01-01T12:00:11Z, `block_ts` 12:21:35Z, latency 1284 s.
- **state lens:** the alarm set's stETH `float` is `0.025635320984763933`, **bit-identical to s129..s133**,
  though the head has moved 26,757,377 → 26,761,760 (4,383 blocks).
⇒ M-583's *inference* "no rebase since 26,757,377" (drawn from an unchanged float) is now **also** a direct
log observation. **OBSERVED, independent of the accrual model.** The 2027-01-02 event has **not** occurred at
head 26,761,770; it is ~9.3 h after this tick's start (tick 03:02Z, event ~12:21Z).

## 7. OBSERVED — alarm set, parameter watch, fee series (all executed, all green — rule 102)

`import Crypto, requests` **absent at container start for the 18th consecutive tick** (s117..s134); installed
Crypto 4.8.1 / requests 2.34.2 **before** the set was run.

```
# standing watch s134 20270102T0304Z rpc=https://eth.drpc.org
impl rc=0  wiring rc=0  pause rc=0  soap rc=0  emerg rc=0
WATCH 0x1985a20 | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0 emerg_not_owner=0
stETH supply=26.099860015917816652 float=0.025635320984763933 AM=31.437960176416559587 LP=30.391825238025409316 coverage=1.035265x rate=1.164443993932917775
weETH supply=0.438684912160995870 float=0.486320372188819783 AM=0.000000000000000000 LP=0.486320372188819783 coverage=1.000000x
USDC  supply=70196.480104 float=2750.208094 AM=90604.376375 LP=92645.944988 surplus=708.639481 coverage=1.007649x
USDT  supply=12839.637171 float=751.222950 AM=17205.327044 LP=17057.964104 surplus=898.585890 coverage=1.052678x
# SUMMARY 24 paused / 52 not-paused of 76 state-changing selectors; 7 not present in impl compare set
WIRING GREEN - every pointer matches the S2/S20 baseline
PARAM 0x1985a20 | keys=75 drift=1 new=0
FEE-SERIES 26761760 | withdraw_fee_moves=0 | request_fee_moves=0 | last_withdraw_move=26761323 | window=[26761651, 26761760] | events=0
```

- Five sub-probes `rc=0`, all six watch terms 0, pause **24/52 of 76**, `WIRING GREEN`.
- Both legacy `surplus` invariants **byte-identical to s65..s133** (`708.639481` / `898.585890`).
- `PARAM` `drift=1` is the **already-recorded s130 fee move** (`withdrawManager.getWithdrawFee
  9271774321361920 -> 7368655560654280`), not a new move (rule 180).
- `FEE-SERIES`: **0** withdraw-fee and **0** request-fee moves over **110** blocks
  `[26,761,651, 26,761,760]` ⇒ fee **0.736866 %** (`7,368,655,606,542,800`, set at 26,761,323) has held
  **437 blocks**. Quote: value + block + move count (rule 146) — not "unchanged since".

## 8. Method rules (binding, extends the set to 198)

**(197) An exact cadence in TIME does not license an exact window in BLOCK space — measure the estimator's
out-of-sample error before quoting a block window, and always quote which estimator produced it.** The frame
here is 29/29 exact at 86,400 s and its report time is 12:00:11Z on 30/30, yet the best naive block estimator
missed the next event's block by 11.0 blocks on average and 41 at worst (27 out-of-sample predictions). The
latency band (96 s = 8 slots) is 4× narrower than that error, so a window built from the band alone is
miscalibrated by construction. Corollary: a prereg window's half-width must be at least the block-prediction
error, and the honest statement of a time-driven event is its **time** window; the block window is a
convenience with a measured ±.

**(198) An instrument must refuse to compare against a constant that has expired.** A frozen window that
ended N blocks *before* head is not evidence that two signals disagree; printing "independent signal
disagrees" for it converted a finished prereg into a permanent false alarm in this harness (11,517 blocks of
silence after the event fired). Windows are passed explicitly, compared only while ahead of head, and
otherwise reported `STALE ... NOT COMPARED` with `overlap = null` — never `NO`.

## 9. What this tick did NOT measure (recorded, never flat)

- The authority probe: **not due** (ran s133, next due **s136**); crawler only on a membership change (rule 84).
- `fee-edge-four-pool.py`: trigger **did not fire** (fee quiet, AM `totalSupply` constant, stETH `idle`
  unmoved) ⇒ deliberately not re-run (S157/M-574).
- The 11 inner `MorphoFlashLoanFuse` actions (vault-internal, out of scope); the venue **selector** (declared
  out of scope — not narrated); B-reachability at historical blocks (S152: two pins, both no).
- No new economic hypothesis is opened or claimed. This tick retires a standing instrument debit and
  **corrects two record statements** (the band `[1296, 1380]` and the implicit "a 9-block window is the due
  window").

## 10. Verdict

**NOT PAYABLE. S28 stands.** Every quantity measured here is Lido's own `TokenRebased` topic and block
timestamps plus the in-scope lanes' unchanged invariants; nothing in-scope moved, and the corrected band and
block-error numbers are instrument calibration for the rebase clock (M-424/M-430), not a candidate. The record
still has **zero open hypotheses**; the only change to its open-question list is that the next event now has a
**measured** ±, in both clock spaces.
