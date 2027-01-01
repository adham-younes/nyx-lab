# S145 — the AM leg's drift is now measured on WALL CLOCK (and the USDC lane's "rise" is not accrual)

Tick s118, 2027-01-01T03:21Z start / 03:4xZ end, sandbox clock. Head at start **26,754,696** (`0x1983e88`),
head at the per-lane pin **26,754,700**; every measurement below is read-only (`eth_call`,
`eth_getBlockByNumber`, `eth_getLogs`) at an explicit block. **No transaction was sent.** Stage is
`post_window_readonly` (grant `G-5c3e21e6a836` expired 2026-12-25T04:45Z; `findings/RENEWAL-REQUEST.md`).

Labels: **OBSERVED** = raw output reproduced by the printed command; **INFERRED** = derived from observed
numbers with the derivation shown; **HYPOTHESIS** = not established; **UNKNOWN** = not measured.

---

## 0. Alarm set (run first, rule 107) — green, nothing open

`bash findings/harness/standing-watch.sh s118` → `findings/snapshots/watch-s118-20270101T0321Z/`:

```
WATCH 0x1983e8b | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0 emerg_not_owner=0
stETH supply=26.099860015917816652 float=0.025633425915716737 AM=31.422555878440471319 LP=30.376419044980273854 coverage=1.035283x rate=1.163853715171432483
weETH supply=0.438684912160995870 float=0.486320372188819783 AM=0.000000000000000000 LP=0.486320372188819783 coverage=1.000000x rate=1.108586957762390199
USDC  supply=70196.480104 float=2750.208094 AM=90596.007527 LP=92637.576140 surplus=708.639481 coverage=1.007650x
USDT  supply=12839.637171 float=751.222950 AM=17204.644954 LP=17057.282014 surplus=898.585890 coverage=1.052680x
# SUMMARY 24 paused / 52 not-paused of 76 state-changing selectors; 7 not present in impl compare set
WIRING GREEN - every pointer matches the S2/S20 baseline
```

- **OBSERVED** — all five sub-probes `rc=0` (`impl`, `wiring`, `pause`, `soap`, `emerg`); printed pin
  `0x1983e8b` = **26,754,699**; pause **24 paused / 52 not-paused of 76**, **0 DISAGREE**; both legacy
  `surplus` invariants byte-identical to s65..s117 (`708.639481` / `898.585890`); `float`
  bit-identical to s114..s117 (`0.025633425915716737` — no stETH rebase since 26,750,230); coverage
  `1.035283x / 1.000000x / 1.007650x / 1.052680x`; `WIRING GREEN`.
- **OBSERVED** — per rule 152 the absolute `AM` column above belongs to the **first** sub-probe, not to the
  printed pin; no delta in this finding uses it.

`RPC=https://eth.drpc.org python3 findings/harness/param-watch.py` → `.../s118-.../param.txt`:

```
   withdrawManager.getWithdrawFee                           9271774321361920
PARAM 0x1983e8b | keys=75 drift=0 new=0
```

- **OBSERVED** — pin **26,754,699**, 75 keys, `drift=0 new=0`; fee `9,271,774,321,361,920`
  (**9th** identical head read).

`python3 findings/harness/fee-event-series.py` → `.../s118-.../fee-event-series.txt`:

```
# fee-event-series manager=0xad88f84c152f9a65f71472235f9e8f3f63abee79 window=[26754625, 26754699] head=26754699 log_rpc=https://rpc.mevblocker.io chunk=3000
FEE-SERIES 26754699 | withdraw_fee_moves=0 | request_fee_moves=0 | last_withdraw_move=NONE | window=[26754625, 26754699] | events=0
```

- **OBSERVED** — **0** fee-update events over `[26,754,625, 26,754,699]` = **75 blocks**, so the withdraw fee
  has held **≥ 1,884 blocks** since 26,752,987 (quoted as a **COUNT**, rule 146 — never "unchanged since").

---

## 1. THE WORK ITEM — the drift is decomposed on measured time, not on slot count

Every cross-tick check of the stETH AM leg so far (s116 → s117) converted a **block** span to seconds with
the assumption `elapsed = 12 × (hi − lo)`. Under that assumption a **missed slot** and a **change of the
accrual rate** are the same observation: both make the observed delta larger than `rate × 12 × nblocks`.
M-513's per-second rate was therefore confirmed only up to that confound.

New committed instrument `findings/harness/steth-mw-drift-slots.py`: it reads the **timestamp of every block
in the span** (`eth_getBlockByNumber`), so `elapsed` is measured; it prints observed vs predicted delta,
the residual, implied slots = `elapsed/12`, and **every inter-block gap ≠ 12 s** (the skipped-slot witness);
it also reads `shares(treasury)` at both pins so a pure rate move is separated from a share move.

### 1.1 Calibration first (rule 149): both pins reproduce earlier ticks to the wei

`RPC=https://eth.drpc.org python3 findings/harness/steth-mw-drift-slots.py 26754500 26754699` →
`findings/snapshots/s118-20270101T0321Z/mw-drift-slots-long.txt`:

- **OBSERVED** — `mw(26,754,500) = 31,422,562,980,882,542,776` is **identical to s116/M-515's pin** and
  `mw(26,754,637) = 31,422,558,066,566,564,041` is **identical to s117's pin**. The reader agrees with two
  independently recorded ticks to the wei before it is used for anything new.

### 1.2 The measurement — one 24 s gap explains the whole excess, to 3 parts in 10¹⁰

`... steth-mw-drift-slots.py 26754637 26754699` → `.../mw-drift-slots.txt`:

```
PIN lo=26754637 mw=31422558066566564041 shares=2844611436591447877984 ts=1798772939
PIN hi=26754699 mw=31422555806698632213 shares=2844611436591447877984 ts=1798773695
WALL elapsed=756s over 62 slots | assumed-by-slot-count=744s | excess=12s
MW   observed=-2259867931828 predicted=-2259867932532 residual=704 (3.115e-10 of the span)
IMPLIED_SLOTS 63.0000 vs slot_count 62 => skipped=1.0000
SHARES step=0 (pure rate move)
GAPS n=1
   gap block=26754667 dt=24s
# VERDICT RATE_CONSTANT_WALLCLOCK_EXPLAINED
```

`... steth-mw-drift-slots.py 26754500 26754699` → `.../mw-drift-slots-long.txt` (the same span, 3× longer):

```
WALL elapsed=2400s over 199 slots | assumed-by-slot-count=2388s | excess=12s
MW   observed=-7174183910563 predicted=-7174183912800 residual=2237 (3.118e-10 of the span)
IMPLIED_SLOTS 200.0000 vs slot_count 199 => skipped=1.0000
SHARES step=0 (pure rate move)
GAPS n=1
   gap block=26754667 dt=24s
# VERDICT RATE_CONSTANT_WALLCLOCK_EXPLAINED
```

- **OBSERVED** — the excess time is **exactly 12 s in both spans** and comes from **one** block,
  **26,754,667**, whose `dt` is 24 s. Implied slots are **63.0000 over 62** and **200.0000 over 199** —
  one skipped slot in each, the *same* one, so the long span is not adding a second event.
- **OBSERVED** — `shares(treasury)` is **bit-identical at both pins of both spans**
  (`2,844,611,436,591,447,879,984`) ⇒ the move is a **pure rate move**, not a share move.
- **OBSERVED** — the residual is **+704 wei / 62 slots** and **+2,237 wei / 199 slots** =
  **+11.2 wei per elapsed slot in both spans** ⇒ the residual scales with *time*, not with the span end.
- **INFERRED** — the two spans therefore agree that the wall-clock model
  `d(mw)/dt = −2,989,243,297 wei/s` (M-513) is right to **3.1 × 10⁻¹⁰ of the span**, and the fitted rate is
  **−2,989,243,296.07 wei/s** (the calibrated value is high by **0.93 wei/s**; the sign of the accrual is
  confirmed a **second** time across a tick boundary, extending s117's single confirmation).
- **INFERRED** — this **retires the missed-slot/rate-change confound** for M-513: within a 200-block window
  the treasury's `maxWithdraw` falls at a constant per-second rate and the only deviation from a 12 s-per-
  block schedule is a **measured** 24 s gap. A rate change is not needed to explain any of the observed
  decline, and none is present at the 10⁻¹⁰ level.
- **OBSERVED — second independent skipped-slot witness.** S140/M-502 diagnosed a missed slot at
  **26,754,121** from a 2× accrual step. This tick adds a **different** one at **26,754,667**, and unlike
  S140's it is witnessed directly by the block timestamp rather than inferred from the economics.

---

## 2. The USDC lane's `mw` "rose" over 62 blocks — it is an OSCILLATION, and the accrual under it is NEGATIVE

The two-point read of the USDC lane at s117's pin and this tick's pin gives `+91,747` wei
(`90,595,915,091 → 90,596,006,838`), which reads as "USDC `mw` is rising". Five pins inside the same span
show that reading is an artefact of the two-point lens (rule 146's blind-interval family, now on a **sign**):

`RPC=https://eth.drpc.org AM=0x43Ee0243eA8CF02f7087d8B16C8D2007CC9c7cA2 TREASURY=0x137000352B4ed784e8fa8815d225c713AB2e7Dc9 PINS=26754637,26754653,26754668,26754684,26754699 python3 findings/harness/steth-mw-drift-slots.py` → `.../usdc-mw-pins.txt`:

```
PIN 26754637 mw=90595915091 shares=8038834755073 ts=1798772939 vault_supply=14874405419019 totalAssets=167631306208
PIN 26754653 mw=90595973342 ... | d_mw=58251  d_ts=192 | d_supply=1163286 d_totalAssets=120893
PIN 26754668 mw=90595967827 ... | d_mw=-5515  d_ts=192 | d_supply=0       d_totalAssets=-10206
PIN 26754684 mw=90595962311 ... | d_mw=-5516  d_ts=192 | d_supply=0       d_totalAssets=-10206
PIN 26754699 mw=90596006838 ... | d_mw=44527  d_ts=180 | d_supply=906582  d_totalAssets=92606
```

- **OBSERVED** — the treasury's USDC AM **shares are constant** (`8,038,834,755,073`) at all five pins ⇒ the
  in-scope holder is passive; everything that moves `mw` moves the **rate**.
- **OBSERVED** — `mw == floor(shares × totalAssets / totalSupply)` with **residual 0 at all 5 pins**
  (`90,595,915,091 / 90,595,973,342 / 90,595,967,827 / 90,595,962,311 / 90,596,006,838`). This extends
  M-440's "share-bound, not liquidity-capped" conclusion from the stETH AM to the **USDC AM**, and it is a
  stricter statement: `mw` is *exactly* the ERC4626 share price applied to the treasury's shares.
- **OBSERVED** — in the **two intervals where `totalSupply` is constant** (`d_supply=0`) the rate falls by
  **−686,145,019 / −686,145,020** per 1e18 per 192 s, i.e. `totalAssets` falls **−10,206 per interval** =
  **−53.2 wei/s** ⇒ **the USDC AM leg's own accrual is NEGATIVE too**, the same sign as the stETH leg
  (M-513), not positive.
- **OBSERVED** — in the two intervals where `totalSupply` **jumps** (`+1,163,286` and `+906,582` shares) the
  rate **rises** (`+7,246,206,415` and `+5,538,977,821` per 1e18) and the treasury's `mw` rises
  **+58,251** and **+44,527** wei.
- **INFERRED** — the net `+91,747` over the span is `+58,251 − 5,515 − 5,516 + 44,527`: **two up-legs
  around two down-legs**. The up-legs coincide exactly with third-party **share mints** into the public AM
  vault; the down-legs are the underlying accrual. A two-point reading of this lane cannot distinguish the
  two and would have reported "rising".
- **INFERRED — magnitude.** Per event the treasury's value moves **+58,251 / 90,595,915,091 = 6.43 × 10⁻⁷**
  (0.0000643 %). Against the lane's `mw` of **90,596.006838** USDC that is **0.058251 USDC**. This is the
  same order as the lane's per-interval accrual and is **not** a payment path: realising it would require
  controlling the vault's mint price, and the treasury's own shares are unchanged by it.
- **UNKNOWN (recorded, not attributed).** *Why* a third-party mint raises the existing holders' rate is not
  measured. Two candidate explanations, neither tested: (i) the mint is priced against a `totalAssets` that
  is stale relative to the assets actually transferred (a fuse/position revaluation landing in the same
  interval), or (ii) the vault's mint path charges a fee that is credited to existing holders. Deciding
  between them needs the mint's own `Deposit` event and the vault's `totalAssets` decomposition, which is
  **not** in this tick's scope. Recorded so it is not re-derived: **the up-leg is a third-party flow, the
  down-leg is accrual, and the in-scope treasury is passive in both.**

---

## 3. Per-lane bound row at `blockNumber−1` = 26,754,699

`RPC=https://eth.drpc.org python3 findings/harness/fee-edge-four-pool.py 26754699` → `.../per-lane-full.txt`
(per-lane lines only — the `# TABLE` row mis-renders its columns and is never quoted):

| lane | `idle` | `mw` = NAV | `X_obs` | residual vs `ceil(idle/(1−fee))` | mode |
|---|---|---|---|---|---|
| stETH | `2,253,863,002,827,023,955` | `31,422,555,806,698,632,213` | `2,274,955,880,340,597,205` | **0** | liquidity-bound, next fails `BALANCE_EXCEEDED` |
| weETH | `0` | `0` | `0` | 0 | empty |
| USDC | `11,269,727,707` | `90,596,006,838` | `90,596,006,838` | `+79,220,810,881` | **mw-payable** |
| USDT | `11,116,675,375` | `17,204,644,823` | `17,204,644,823` | `+5,983,933,545` | **mw-payable** |

- **OBSERVED** — stETH `idle` **bit-identical to s109..s118** (**12th** confirmation of M-396);
  `X_obs == model` residual **0** (**9th** pin of S94/M-339); implied fee `9,271,774,321,361,921` =
  global `+1` wei; `f* 92.827245 %` = **91.900067 pp** below the live fee; `NAV==mw` on all four lanes.
- **OBSERVED** — USDC `idle` bit-identical to s117 ⇒ the 26,754,245 edge has held **≥ 454 blocks** (extends
  s117's ≥392 by 62; no new mode edge ⇒ no new bisect, rule 147). Its `mw` is `mw-payable` and its move is
  the oscillation of §2, not a step.
- **OBSERVED** — USDT `mw` `17,204,644,823` vs s117's `17,204,648,948` over **62 blocks** =
  **−4,125 / 62 = −66.5 per block**, continuous ⇒ **drift**, not a step (rule 139); `idle` bit-identical to
  s117.
- **OBSERVED** — weETH `0/0/0`.

---

## 4. Full-history fee series — see `findings/snapshots/s118-20270101T0321Z/fee-series-full-26400k.txt`

`python3 -u findings/harness/fee-event-series.py --from 26400000 --to 26600000 --no-cursor` (background,
`timeout 1500`, `-u`; never in the foreground — rule 102). The span `[26,400,000, 26,600,000]` was
**UNMEASURED** at s115 and s117 (S142 bounded it and returned no verdict). Its result is recorded in §4.1
below **only if** the run produced a `FEE-SERIES` line; a bounded run with no verdict stays UNMEASURED.

### 4.1 Result — MEASURED, and it falsifies the "narrow band" reading of S144's magnitude claim

Run (patched harness — see §4.2 for why the first attempt produced nothing):

`python3 -u findings/harness/fee-event-series.py --from 26400000 --to 26600000 --no-cursor` →
`.../fee-series-full-26400k.txt`, tail line:

```
FEE-SERIES 26754739 | withdraw_fee_moves=256 | request_fee_moves=256 | last_withdraw_move=26599842 | window=[26400000, 26600000] | events=512
```

- **OBSERVED** — **512 events = 256 `WithdrawFeeUpdated` + 256 `RequestFeeUpdated`** over
  `[26,400,000, 26,600,000]`; the `RAW_LOGS` line counts the same 512 before any value witness runs.
- **OBSERVED** — **256/256 pairs** are matched (each `REQ_FEE` nonce `n` followed by the `WD_FEE` nonce `n+1`)
  and **256/256 pairs carry the same value** ⇒ the "pair" construct of M-508 holds on **every** pair in this
  span, not only on the 32 recent ones.
- **OBSERVED** — **every** event comes from `0x6d3be3f86fb1139d0c9668bd552f05fcb643e6e6`; **0** rows with a
  missing nonce, **0** with a missing value.
- **OBSERVED** — **256 distinct** withdraw-fee values, band **`2,510,663,116,723,060` (0.251066 %) …
  `93,600,238,171,834,750` (9.360024 %)**; **130** up / **125** down transitions; consecutive `WD_FEE`
  blocks are **285 … 9,276** apart (moves arrive in bursts, not on a schedule).
- **OBSERVED** — earliest move in the span **26,400,105** (0.267831 %), latest **26,599,842** (0.560700 %).
- **OBSERVED — the span is bounded at both ends**: `[26,400,000, 26,600,000]` is now measured; it is **not**
  the whole history — `26,400,105` is the earliest move *inside* the window, so the interval below 26,400,000
  remains **UNMEASURED** (§5).

**Consequence for S144/M-517 (a robustness check, not a retraction).** S144 computed the fee's whole effect
from the **32-move recent band** (0.819970 % … 1.143173 %) — a reader could object that the operator's
historical range is far wider. It is: the measured maximum is **9.360024 %**, **8.2×** the top of the recent
band. Recomputed at the **historical maximum**, on this tick's pin
(`idle = 2,253,863,002,827,023,955`, `mw = 31,422,555,806,698,632,213`):

| fee | `X = ceil(idle/(1−fee))` | `X / mw` | wall / X | `f* − fee` |
|---|---|---|---|---|
| live `0.927177 %` | `2,274,955,880,340,597,205` | 7.2399 % | 13.812× | 91.900067 pp |
| **historical max `9.360024 %`** | `2,486,610,321,124,852,655` | **7.9135 %** | **12.637×** | 83.467221 pp |

- **OBSERVED/INFERRED** — even at the highest fee the setter has **ever** used, the share cap moves the
  treasury's exit from 7.24 % to 7.91 % of the wall: the lane remains **12.6×** short, and the crossing `f*`
  is still **9.92×** above the historical maximum. **S144's magnitude conclusion survives the widest measured
  band**, so "the fee does not track the wall" is not an artefact of using recent moves only.
- **OBSERVED** — the fee's measured history is now `[26,400,000, 26,754,699]` = 256 moves (this span) + 61
  pairs in `[26,600,000, 26,701,765]` (S142) + 32 pairs in `[26,700,000, 26,754,323]` (S142) — the last two
  **overlap** in `[26,700,000, 26,701,765]`, so they are **not** summed here; the union is measured, the
  total is not quotable without de-duplication (rule 146: quote a count, and name the window it counts).

### 4.2 Instrument defect found and fixed this tick (rule 159)

The **first** run of the same command returned **no verdict**: `eth_getLogs` succeeded (the span was fetched)
but the per-event value witness (`eth_call getWithdrawFee` at each move block, 512 calls) hit
`HTTP Error 429: Too Many Requests` on `drpc` after 3 tries and the harness **raised**, discarding an event
list it had already paid for. A bounded run that dies mid-value-witness is **UNMEASURED**, not empty
(rule 102) — and the failure mode is silent: the file held only the header and the traceback.

Patched, minimally, in `findings/harness/fee-event-series.py`:

1. `rpc()` now retries **5** times with a **2 + 4i** s backoff (429 is a rate limit, not a verdict);
2. the **count witness is printed before** the value witness (`# RAW_LOGS <n> events` plus one `RAW` line per
   event), so a later failure can never destroy the event list;
3. `fee_at()` failure is **non-fatal** (`value_after=-`), because the event's existence is the count and the
   value is a second, independent witness.

The re-run above is the patched instrument; its `# RAW_LOGS 512` and its `events=512` agree, and every value
witness resolved (`0` missing).

---

## 5. What this tick did NOT measure (recorded, never as "flat")

- **second clock** (`lido-oracle-clock.py`) — not re-run this tick; the wall-clock leg stands as measured at
  s104/s109 (latency 1,308 s inside `[1296,1380]`, block projection `[26,750,253, 26,750,261]` overshot by
  23 blocks). Not re-measured ⇒ **not** flat.
- **authority probe** — **not due** (3-tick cadence: s117 → next s120). Crawler only on a membership change
  (rule 84).
- **stETH re-bisect / USDC bisect** — not run (no fee move, `idle` bit-identical, no new mode edge; rules
  90 / 147).
- **preregs** — not re-recorded (rule 98).
- **role-100 holder** — still outside the probed candidate set (S144 §3 UNKNOWN), unchanged.
- **fee history below 26,400,000** — **UNMEASURED** (the earliest move inside the new span is 26,400,105, so
  the window is bounded below by the scan, not by the history). Next span: `[deploy(manager), 26,400,000]`;
  resolve the manager's deploy block by code-presence bisect first, never by a guess.
- **the USDC vault mint's pricing** (§2 UNKNOWN) — not attributed this tick.
- **pycryptodome** — **absent at tick start** in this container and installed this tick (`pip install
  pycryptodome` → **4.8.1**); `import Crypto` re-checked before the fee instruments ran. This is the same
  environment drift s117 recorded — it recurs per container, so it is re-checked every tick, not assumed.

---

## 6. Verdict

**NOT PAYABLE. S28 stands.** Nothing in this tick moves the payability chain:

- the stETH lane's wall is a **liquidity** wall (`idle` 2.254 stETH vs `mw` 31.423 stETH, **12th**
  bit-identical reading), and its decline is now measured as a **constant wall-clock rate** with a
  **measured** skipped slot — an accrual direction, not an exploitable step;
- the USDC lane is `mw-payable` and its `mw` is *exactly* `floor(shares·TA/TS)`; its oscillation is
  third-party vault flow of **6.4 × 10⁻⁷** relative magnitude against a passive in-scope holder;
- the withdraw fee is a **single-key, range-capped operator parameter** (M-510/M-510b) that has now held
  **≥ 1,884 blocks** and whose whole band moves the exit by **0.0255 %** of the wall (M-517); its **full
  measured history** (256 moves in `[26,400,000, 26,600,000]`, max **9.360024 %**, all from the one role-902
  EOA) leaves the lane **12.6×** short of the share cap, so the magnitude conclusion is not a narrow-band
  artefact (rule 160).

**Method rules added: 156** (a drift measured against a **block count** cannot separate a missed slot from a
rate change — measure the timestamps of the span and print every gap ≠ 12 s; the residual then belongs to
the rate, and `residual/slots` is the diagnostic that says which), **157** (a two-point reading of a quantity
whose two legs have **opposite signs** is not a trend — five pins, not two, before the words "rising" or
"falling" are used, and the sign of the underlying leg is read from the intervals where the *other* input is
held constant), **158** (when an in-scope holder's position is *passive*, every move of its value is a
**rate** move: check `mw == floor(shares·TA/TS)` at the pin before attributing anything to flow),
**159** (a scan whose *count* witness succeeded and whose *value* witness then failed must still report the
count: print the event list before enriching it, and never let a 429 turn a paid-for `eth_getLogs` into
`UNMEASURED` — the instrument's output order is part of its correctness), **160** (a magnitude claim computed
on a *recent* band must be re-checked against the **full measured history** before it is called robust: here
the historical fee maximum is **8.2×** the top of the recent band, and the conclusion survived only because
it was recomputed — the check is cheap and the objection is obvious).

