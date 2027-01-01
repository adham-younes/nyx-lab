# S149 — the last unmeasured fee span is measured, by two independent lenses, and the historical fee maximum was 50 %

Tick s122, 2027-01-01T05:01Z start (sandbox clock), head at start **26,755,197** (`0x198407d`), head at end
**26,755,320**. Read-only (`eth_call`, `eth_getLogs`, `eth_getCode`, `eth_blockNumber`). **No transaction was
sent.** Stage `post_window_readonly` (grant `G-5c3e21e6a836` expired 2026-12-25T04:45Z;
`findings/RENEWAL-REQUEST.md`).

Labels: **OBSERVED** = reproduced by the printed command; **INFERRED** = derived with the derivation shown;
**HYPOTHESIS** = not established; **UNKNOWN** = not measured.

**Result in one line.** The span the brief has carried as "UNMEASURED since s115" is now **measured end to end**:
the WithdrawManager deployed at **23,617,599**, and over `[23,617,599, 26,399,999]` its two fee events fired
**917** times — **458** `WithdrawFeeUpdated` + **459** `RequestFeeUpdated` — over **100.0000 %** of the blocks
with **0** failed chunks. A second lens that never calls `eth_getLogs` (recursive value bisect on
`getWithdrawFee()` / `getRequestFee()`) counts **458** and **458** value transitions on the same span, and the
two lenses agree on **every** withdraw-fee transition block. The **historical maximum withdraw fee was
50.000000 %**, not the 9.360024 % recorded at s118 — a **record correction**, and at that maximum the lane is
still below the wall crossing, so S144's magnitude conclusion is *strengthened*, not weakened. **NOT PAYABLE;
S28 stands** — this is operator-parameter history on an out-of-scope manager; no in-scope contract's behaviour
moves.

---

## 0. Alarm set (run first) — green

`bash findings/harness/standing-watch.sh s122` → `findings/snapshots/watch-s122-20270101T0502Z/` (sub-probe
logs; the composite lines below).

```
WATCH 0x198407f | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0 emerg_not_owner=0
stETH supply=26.099860015917816652 float=0.025633425915716737 AM=31.422537799497016700 LP=30.376400966036819232 coverage=1.035283x rate=1.163853022487891514
weETH supply=0.438684912160995870 float=0.486320372188819783 AM=0.000000000000000000 LP=0.486320372188819783 coverage=1.000000x rate=1.108586957762390199
USDC  supply=70196.480104 float=2750.208094 AM=90596.352492 LP=92637.921105 surplus=708.639481 coverage=1.007650x
USDT  supply=12839.637171 float=751.222950 AM=17204.611953 LP=17057.249013 surplus=898.585890 coverage=1.052681x
# SUMMARY 24 paused / 52 not-paused of 76 state-changing selectors; 7 not present in impl compare set
WIRING GREEN - every pointer matches the S2/S20 baseline
```

- **OBSERVED** — all five sub-probes `rc=0`; printed pin `0x198407f` = **26,755,199**; six SOAP terms `0`,
  `impl_drift=0`, `wiring_drift=0`, pause **24/52 of 76** with **0 DISAGREE**, `emerg_not_owner=0`, `WIRING
  GREEN`; both legacy `surplus` invariants byte-identical to s65..s121 (`708.639481` / `898.585890`); `float`
  bit-identical (`0.025633425915716737`, no stETH rebase since 26,750,230).
- **OBSERVED** — `RPC=https://eth.drpc.org python3 findings/harness/param-watch.py` → `PARAM 0x1984080 |
  keys=75 drift=0 new=0`; `withdrawManager.getWithdrawFee` = `9271774321361920` (**13th** identical read).
- **OBSERVED** — `python3 findings/harness/fee-event-series.py` →
  `FEE-SERIES 26755200 | withdraw_fee_moves=0 | request_fee_moves=0 | last_withdraw_move=NONE | window=[26754999, 26755200] | events=0`.
  **0** fee moves over **202** blocks ⇒ the withdraw fee has held **≥ 2,385 blocks** since 26,752,987 (a COUNT,
  rule 146).
- **OBSERVED** — `pycryptodome` **and** `requests` were both absent again at container start (**6th** consecutive
  tick, s117..s122) and were installed before the alarm set (`Crypto` 4.8.1, `requests` 2.34.2).

---

## 1. The instrument — one file, two lenses that cannot fail the same way

`findings/harness/fee-span-census.py` (new this tick):

| lens | command | what it bounds | blind spot |
|---|---|---|---|
| **log** (`eth_getLogs`, topic-filtered, adaptive chunk, dedupe by `(tx, topic0)`) | `python3 findings/harness/fee-span-census.py --from 23617599 --to 26400000 --chunk 10000` | **EVENTS** | an RPC that silently truncates would hide events (defended: coverage counter + `GAP` lines, rule 102) |
| **value bisect** (`eth_call` pins + recursive bisect) | `python3 findings/harness/fee-span-census.py --mode value-bisect --from 23617599 --to 26400000 --pin 25000` | **NET TRANSITIONS**, each dated to one block | a set-and-revert back to the same value strictly inside one pin interval leaves both endpoints equal |

- **OBSERVED** — the deploy block is **measured, not assumed**: `code-presence bisect` on
  `0xad88f84c152f9a65f71472235f9e8f3f63abee79` (WithdrawManager) gives **23,617,599**. The brief's
  "deploy block is now KNOWN (20,855,940)" is the **PlasmaVault's** deploy block (S148/M-535), **not** the
  manager's; using it would have scanned 2.76 M blocks of an address that did not exist yet. Same rule as
  S148/M-535, applied to a second contract.
- **OBSERVED** — the getter selector is **computed** (`keccak("getWithdrawFee()")[:4]`), never typed; the
  hand-typed `0xdaf635de` in the first draft of this harness is `updateWithdrawFee`, the setter (rule 18 again).
- **OBSERVED** — **calibration before use**, on a window whose answer was already measured at s115:
  `--from 26400000 --to 26410000 --pin 5000` → log lens **18** events (`9` withdraw + `9` request), value lens
  **9** transitions, and the nine transition blocks are the nine `WithdrawFeeUpdated` blocks. The instrument
  reproduces a known answer before it is pointed at an unknown one.

---

## 2. The census — 917 events over 100.0000 % of the span

```
CENSUS manager=0xad88f84c152f9a65f71472235f9e8f3f63abee79 deploy=23617599 span=[23617599, 26399999] chunk=10000
COVERAGE blocks_answered=2782401 of 2782401 (100.0000%) failed_chunks=0
COUNTS total=917 {"RequestFeeUpdated": 459, "WithdrawFeeUpdated": 458}
VERDICT MEASURED | events=917 | elapsed=1184s
```

- **OBSERVED** — **458** withdraw-fee events and **459** request-fee events in `[23,617,599, 26,399,999]`,
  **every** block of the span answered, **0** failed chunks. Raw log
  `findings/snapshots/s122-20270101T0502Z/fee-span-census.log` (917 event rows with block + topic + tx hash).
- **OBSERVED** — the fee was **0** from deploy until **23,683,199**, where the first pair fired
  (`RequestFeeUpdated` 23,683,184 → `WithdrawFeeUpdated` 23,683,199, `0 → 1e15` = 0.100000 %).
- **OBSERVED** — this closes the window the brief carried as "fee history below 26,400,000 is UNMEASURED". The
  previously measured windows `[26,400,000, 26,600,000]` (256 pairs, S145/M-522) and `[26,700,000, 26,754,323]`
  (32 pairs, S142/M-509) are **disjoint** from this one, so **no de-duplication is needed** and a whole-history
  total can now be quoted for the first time: **458 withdraw-fee events below 26,400,000 + 256 + 32 = 746** over
  `[23,617,599, 26,754,323]`, with the sub-span `(26,600,000, 26,700,000)` and `(26,754,323, 26,755,320)` still
  **not scanned by the log lens** (recorded UNMEASURED, never flat).

---

## 3. The two lenses agree — 458 = 458, transition by transition

```
VALUE-BISECT manager=0xad88...ee79 span=[23617599, 26399999] pins=113 pin=25000 calls=5165
TRANSITIONS 458
  23683199 0 -> 1000000000000000  (0.000000% -> 0.100000%)
  ...
  26399505 2433823347943140 -> 2999946250643890  (0.243382% -> 0.299995%)
ENDPOINT 26399999 fee=2999946250643890 (0.299995%)
```

- **OBSERVED** — withdraw-fee **transitions = 458 = events**, and the two lists are the same blocks
  (`23683199 … 26399505`). Request fee: **458** transitions against **459** events ⇒ exactly **one** request
  event set the value it already had (a no-op write). Raw
  `findings/snapshots/s122-20270101T0502Z/{fee,reqfee}-value-bisect.log`.
- **OBSERVED** — the last transition before 26,400,000 sets the withdraw fee to `2999946250643890` and the
  request fee to the **same** value; the first event of the already-measured window is at 26,400,105 going
  `2999946250643890 → 2678305742215350`, so the two spans **join without a seam**.

---

## 4. RECORD CORRECTION — the historical maximum withdraw fee was **50.000000 %**

- **OBSERVED** — the value lens prints two blocks whose new value is `500000000000000000` (50 %), and the
  segment table built from the 458 transitions gives exactly two 50 % segments:
  **24,916,667 .. 24,916,963** (**297** blocks) and **24,922,651 .. 24,922,950** (**300** blocks).
- **OBSERVED** — the neighbourhood is a genuine spike, not a misread: 24,909,488 `4.753135 %` → 24,912,130
  `31.144420 %` → 24,916,460 `40.680992 %` → 24,916,667 **`50.000000 %`** → 24,916,964 `25.848213 %` →
  24,925,047 `39.942448 %` → 24,925,417 `41.752337 %`, all with 297–301-block durations.
- **OBSERVED** — 458 **distinct** withdraw-fee values in the span, median **0.590404 %**, range
  **0.000000 % .. 50.000000 %**.
- **INFERRED (record correction)** — S145/M-522 recorded "at the historical max the lane is still 12.637× short
  of the share cap", using a maximum of **9.360024 %** taken from `[26,400,000, 26,600,000]`. That was the
  maximum of *that window*, not of the history; the true historical maximum is **50 %**, i.e. **5.34×** higher.
- **INFERRED** — the conclusion survives the correction with a smaller but still wide margin: at the s122 per-lane
  pin (26,755,196) the crossing fees are `f* = 92.827241 %` (stETH) and `f* = 87.560436 %` (USDC), so at a 50 %
  fee the lane is still **42.827241 pp** (stETH) / **37.560436 pp** (USDC) below the crossing, i.e. **liquidity
  still binds, the fee never did**. S144/M-516..M-519's "not a narrow-band artefact" claim is therefore
  **strengthened**, and the `12.637×` figure in S145 is superseded by `1.74×` (50 % vs 87.56 %) for USDC.
- **UNKNOWN (explicitly not claimed)** — `f*` is a **vault-side** quantity measured at 26,755,196; the idle and
  `maxWithdraw` of the vault at 24.9 M are **not** measured, so "no historical moment crossed its own crossing
  fee" is **not** established. What is established is that a 50 % fee was set and held for ~600 blocks, and that
  at the current vault state such a fee would still not bind.

---

## 5. Pairing — S142's "nonce gap exactly 1" is a majority pattern, not a law

Distance from each of the 458 withdraw transitions to the nearest request transition:

| distance (blocks) | 1 | 2 | 3 | 5 | 6 | 7 | 15 | 18 | 1684 |
|---|---|---|---|---|---|---|---|---|---|
| count | **360** | 79 | 9 | 3 | 2 | 1 | 1 | 1 | 1 |

- **OBSERVED** — **454 / 458** withdraw transitions are within **6** blocks of a request transition, and
  **360 / 458** are exactly **1** apart. The four outliers are 23,683,199 (`d=15`), 24,270,413 (`d=1684`),
  24,627,431 (`d=18`), 25,510,330 (`d=7`).
- **INFERRED** — S142/M-510's "nonce gap exactly 1 in 32/32 pairs" is true of the window it measured and of the
  majority of history, but **not** of history as a whole: at 24,270,413 the withdraw fee moved to 0.150000 %
  **1684 blocks before** the matching request event. The "pair" is an operator habit, not a contract property —
  which is what S142 concluded; only the universality was overstated.

---

## 6. Side measurement — a **new** USDC wall edge, dated, and a 63,888-wei coincidence

- **OBSERVED** — `RPC=https://eth.drpc.org python3 findings/harness/fee-edge-four-pool.py 26755196` (per-lane
  lines only, the `# TABLE` row mis-renders):
  stETH `idle 2,253,863,002,827,023,955` (**bit-identical to s109..s121**, 13th confirmation of S110/M-396),
  `X_obs 2,274,955,880,340,597,205`, residual **0**, next `BALANCE_EXCEEDED`, `f* 92.827241 %` vs live
  `0.927177 %` = **91.900063 pp**; USDC `idle 11,269,791,595`, `mw 90,596,352,837`, `X_obs 11,269,792,854`,
  residual **−105,467,589**; USDT `X_obs == mw = 17,204,612,018` (**mw-payable**); weETH `0/0/0`;
  `NAV == mw` on all four.
- **OBSERVED** — the USDC lane is **WALL-CLOSED** again at 26,755,209
  (`usdc-instant-liquidity-mode.py 26755209`: `mode=WALL-CLOSED`, `ok(mw)=0`, `ok(model)=0`), so a **new**
  open→closed edge exists after s118's `mw-payable` pin. `usdc-wall-flip-bisect.py 26754700 26755209` dates it:
  **last payable block 26,754,741, first closed block 26,754,742**; the earlier edge re-confirmed with
  `usdc-wall-flip-bisect.py 26754100 26754741` → **first payable 26,754,245** (matching M-505).
  Held intervals: **open** `[26,754,245, 26,754,741]` = **497** blocks; **closed** from **26,754,742** through
  26,755,209 = **≥ 468** blocks and continuing.
- **OBSERVED** — the vault's USDC idle moved by **exactly +63,888 wei in block 26,754,742** and nowhere else in
  `[26,754,740, 26,754,743]` (`11269727707 → 11269791595`, `d = +63888`).
- **INFERRED** — 63,888 wei is the **same** delta S147/M-530 measured as the `MorphoSupplyFuse`
  `exit → enter` round trip inside the operator's `execute` tx at **block 26,754,742**. So the flip to
  WALL-CLOSED and the Morpho position refresh are the **same block**, and the idle **rose** while payability
  **fell** ⇒ the binding term is the market-side liquidity the vault pulls through the fuses, not idle. This is
  the S98/M-357 mechanism, now with a second dated instance.
- **HYPOTHESIS (not claimed)** — that the refresh *caused* the flip. Two events in one block is co-location, and
  the direction (idle up, payability down) is compatible with both "the fuse consumed the market's remaining
  liquidity" and "an independent market event landed in the same block". Distinguishing them needs the Morpho
  market's own liquidity at 26,754,741 vs 26,754,742, which is **not** measured.

---

## 7. What this tick does **not** establish

- The fee value is an **operator parameter** on `0xad88…ee79` (WithdrawManager), which is **not** one of the 12
  in-scope addresses (`state/engage/S1-SCOPE-MAP.md`). No in-scope contract's behaviour changes with it.
- The `[26,600,000, 26,700,000]` and `[26,754,323, 26,755,320]` sub-spans were **not** scanned by the log lens
  this tick — recorded **UNMEASURED**, never flat.
- Historical `f*` at 24.9 M (vault idle / `maxWithdraw`) is **UNKNOWN**.
- The Morpho market's liquidity at the flip block is **UNKNOWN**.
- Second clock, stETH re-bisect (no fee move and idle bit-identical), preregs: **not re-measured**, never flat.
- **NOT PAYABLE. S28 stands** — the verdict chain has not moved since s109.

---

## 8. Method (binding, extends the set to 169)

**(168) A span's start block belongs to the contract you are scanning, not to the deployment you measured last.**
The brief carried "deploy block is now KNOWN (20,855,940)" from S148 — that is the **PlasmaVault's** deploy
block. The WithdrawManager's is **23,617,599**, 2.76 M blocks later; a scan started at the vault's block would
have spent its entire budget on ranges where the address had no code and returned a perfectly honest "0 events"
over 2.76 M blocks that mean nothing. Measure the deploy block **per address** with a code-presence bisect, and
print it in the census header so the number is auditable.

**(169) Two lenses are worth their cost only when their blind spots are different, and then the agreement is the
result.** The log lens bounds events but dies on provider truncation; the value lens bounds transitions but
cannot see a set-and-revert inside a pin interval. They disagree on request fee (459 events vs 458 transitions)
and the disagreement is itself a measurement — one no-op write. Calibrate both on a window whose answer is
already known (here `[26,400,000, 26,410,000]`, 9 and 9), then quote the pair, never one lens alone.
