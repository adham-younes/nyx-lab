# S141 — s114: the withdraw fee has moved ELEVEN times in seven days, not twice (the two-point PARAM watch is blind to it), and the USDC lane's WALL-CLOSED mode lifted at block 26,754,245

tick s114 · 2027-01-01T02:02Z · head at start **26,754,306** (`0x1983d02`), head at end **26,754,323**
· mode `post_window_readonly` · read-only (`eth_call` / `eth_getBlockByNumber` / `eth_getLogs`,
**no tx sent**, no fork, no gate op)

Verdict: **NOT PAYABLE; S28 stands.** The prescribed alarm set is green and unchanged. The tick found
two **record corrections**, both measured to the block:

1. **The `withdrawManager.getWithdrawFee` parameter is not a two-move event.** It moved **eleven**
   times between 26,738,994 and 26,752,987, in **propose → apply pairs 1–2 blocks apart**, every one
   of them from the sole role-902 member `0x6d3b…e6e6`. The recorded claim "the fee moved twice
   (26,748,818 / 26,749,414)" (s109/s110) is **FALSIFIED**: the current value
   `9,271,774,321,361,920` was set at **26,752,987**, and three moves (26,750,308 → 0.867809 %,
   26,751,497 → 0.905053 %, 26,752,987 → 0.927177 %) happened *after* the recorded last move.
   The per-tick `param-watch.py` verdict `drift=0` is correct **at its two endpoints** and blind to
   every intermediate move **by construction**.
2. **The USDC lane is no longer WALL-CLOSED.** Its mode flipped back to `mw-payable` at block
   **26,754,245** (`2027-01-01T01:50:11Z`), 41 blocks after the s113 pin, and has held through
   26,754,322 (**77 blocks**). The flip block has **exactly one** tx touching the vault — the same
   0-byte ops EOA, selector `0xbaae8abf` — i.e. the same reallocation mechanism as M-362/M-415/M-479,
   now measured **in the restoring direction**. A probe inside the supposed wall (26,751,300) also
   reads `mw-payable`, so the wall is **intermittent, not a contiguous window**.

Method rules 146/147 are added.

---

## 1. OBSERVED/M-503 — standing watch: six terms 0, WIRING GREEN, coverage and float identical to s113

```
bash findings/harness/standing-watch.sh s114
impl    rc=0  wiring  rc=0  pause   rc=0  soap    rc=0  emerg   rc=0
WATCH 0x1983d05 | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0 emerg_not_owner=0
stETH supply=26.099860015917816652 float=0.025633425915716737 AM=31.422569975711855575 LP=30.376433142251658106 coverage=1.035283x rate=1.163854255299669786
weETH supply=0.438684912160995870 float=0.486320372188819783 AM=0.000000000000000000 LP=0.486320372188819783 coverage=1.000000x rate=1.108586957762390199
USDC  supply=70196.480104 float=2750.208094 AM=90595.629516 LP=92637.198129 surplus=708.639481 coverage=1.007650x
USDT  supply=12839.637171 float=751.222950 AM=17204.670622 LP=17057.307682 surplus=898.585890 coverage=1.052680x

# SUMMARY 24 paused / 52 not-paused of 76 state-changing selectors; 7 not present in impl compare set
WIRING GREEN - every pointer matches the S2/S20 baseline
```

WATCH pin `0x1983d05` = **26,754,309**. Both legacy `surplus` invariants **byte-identical to
s65..s113** (`708.639481` / `898.585890`), `float` **bit-identical to s113** (`0.025633425915716737`,
no rebase since 26,750,230), coverage identical on all four lanes, pause partition and wiring
unchanged. ⇒ the rule-135 invariant legs are **unchanged to the wei** while the USDC lane's *mode*
moves (§3) — the flip is a third-party vault state, not an IPOR state.

Raw: `findings/snapshots/watch-s114-20270101T0202Z/`.

## 2. OBSERVED/M-504 — `param-watch.py`: `drift=0 new=0` over 75 keys; fee **unchanged at its endpoints** — and that is exactly the blind spot

```
RPC=https://eth.drpc.org python3 findings/harness/param-watch.py
   withdrawManager.getWithdrawFee                           9271774321361920
PARAM 0x1983d06 | keys=75 drift=0 new=0
```

`9,271,774,321,361,920` = **5th identical head read**. The s110 baseline (26,753,900) holds this value,
so a baseline→head comparison returns `drift=0` — **and would return `drift=0` even if the fee had
moved and come back, or moved and settled, in between** (§4 shows it did move three times inside that
same interval). Raw: `findings/snapshots/s114-20270101T0202Z/param.txt`.

## 3. OBSERVED/M-505 — the USDC lane's mode flipped at **26,754,245**, bisected on the committed harness

Per-lane row at **26,754,309** (`fee-edge-four-pool.py 26754309`), USDC lane:

```
== USDC am=0x43Ee0243eA8CF02f7087d8B16C8D2007CC9c7cA2 treasury=0x137000352B4ed784e8fa8815d225c713AB2e7Dc9
   idle=11269727707  mw=90595629171  nav(convertToAssets)=90595629171  NAV==mw
   model ceil(idle/(1-fee)) = 11375195957
   X_obs (largest non-reverting withdraw) = 90595629171   residual=79220433214   [mw-payable]
```

vs s113 (`26,754,204`): `X_obs 11,269,424,081`, `residual −105,461,118`,
`next fails: ERC20: transfer amount exceeds balance`, **WALL-CLOSED**. ⇒ the lane's baseline broke
(rule 94) and the rule-135 mode moved.

The transition is dated by the **committed** bisector (not an ad-hoc probe):

```
RPC=https://eth.drpc.org python3 findings/harness/usdc-wall-flip-bisect.py 26754204 26754256
lo 26754204: idle=11269419830 maxWithdraw=90595492175 pay=False eth_call: {'code': 3, 'message': 'execution reverted: ERC20: transfer amount exceeds balan
hi 26754256: idle=11269727707 maxWithdraw=90595559219 pay=True
FLIP: last block with pay=False = 26754244; first block with pay=True = 26754245
      at 26754245: idle=11269727707 maxWithdraw=90595563011 bound=90595563011
      idle move across the flip = 307877 wei
```

An independent lens (`findings/harness/usdc-instant-liquidity-mode.py`, new this tick) agrees on both
ends and adds the vault's own accounting:

```
26754244 ts=1798768199 idle=11269419830 mw=90595478386 supply=14874394968581 totalAssets=167630380391 model=11374885199 ok(mw)=0 ok(model)=0 mode=WALL-CLOSED
26754245 ts=1798768211 idle=11269727707 mw=90595563011 supply=14874396518661 totalAssets=167630554443 model=11375195957 ok(mw)=1 ok(model)=1 mode=mw-payable
26754322 ts=1798769135 idle=11269727707 mw=90595624690 supply=14874398128013 totalAssets=167630686705 model=11375195957 ok(mw)=1 ok(model)=1 mode=mw-payable
```

**Attribution — one tx, the known actor, the known selector.** Block 26,754,245 has **249 txs** and
**exactly one** touching the USDC AM vault or the IPOR treasury:

```
0xe9470480fb7ed92bf8c5c1c2d8b2c49fec8305b75549bbf0c9b37d8d25634da7
  from 0x6d3be3f86fb1139d0c9668bd552f05fcb643e6e6   (ops EOA; sole role-902 member)
  to   0x43ee0243ea8cf02f7087d8b16c8d2007cc9c7ca2   (USDC Fusion PlasmaVault)
  sel  0xbaae8abf = execute((address,bytes)[])      nonce 27,270   status 0x1   523,526 gas   13 logs
  legs: Morpho Blue 0xbbbb…ffcb supply + withdraw on USDC, USDC Transfers,
        vault events 0x8cb8fb94 / 0x95be7602 (fee-manager + asset + amount),
        0xf1adf92e (signed value −133,186), and a vault-share Transfer of 1,550,080 wei
        — the exact totalSupply delta across the flip (14,874,394,968,581 → 14,874,396,518,661)
```

OBSERVED consequences at the flip pin: `idle +307,877` wei, `totalAssets +174,052` wei,
`totalSupply +1,550,080` wei of shares, and `ok(mw)` `0 → 1`. INFERRED: this is the **fourth dated
instance** of the M-362/M-415/M-479 family (ops EOA reallocating the third-party PlasmaVault's USDC
between markets) and the **first measured in the restoring direction** — after it, the vault can pay
its whole share cap instantly instead of reverting at the token layer. The flip is **not** an IPOR
state change: `surplus`, `coverage`, `pause`, `wiring` are unchanged to the wei (§1).

**The wall is intermittent, not a contiguous window.** A probe at **26,751,300** — inside
`[26,748,387, 26,754,244]` — also reads `mw-payable`:

```
== USDC … idle=11269194346  mw=90592138761  X_obs=90592138761  residual=79224293212  [mw-payable]
```

⇒ the closed/open sequence has **at least** these dated transitions: closed 26,739,308 (M-362),
open 26,742,181 (M-415), closed 26,748,387 (M-479), open ≤26,751,300 (this tick), closed again
before 26,754,204 (s113), open 26,754,245 (this tick, held ≥77 blocks to 26,754,322). The
"5,858-block wall" reading is **falsified**; the correct object is an oscillation whose edges are
dated one block at a time (rule 147). Raw: `findings/snapshots/s114-20270101T0202Z/`
(`wall-lift-bisect.txt`, `mode-persist-and-onset.txt`, `flip-26754245.txt`, `per-lane-mid-wall.txt`).

## 4. OBSERVED/M-506 — the fee moved **eleven** times, not twice; the complete dated series

Sampling `getWithdrawFee` across the interval exposed a value (`8,678,091,405,638,130` = 0.867809 % at
26,751,300) that appears in no recorded tick. The authoritative series comes from the contract's own
events (`eth_getLogs` on the manager, `[26,700,000, 26,754,323]`, mevblocker, 3,000-block chunks,
topic-filtered):

| # | propose | apply | fee (wei) | % |
|---|---|---|---|---|
| 1 | 26,738,993 | 26,738,994 | 10,410,065,415,962,150 | 1.041007 |
| 2 | 26,739,884 | 26,739,885 | 10,831,954,427,582,520 | 1.083195 |
| 3 | 26,745,245 | 26,745,246 | 11,424,147,653,813,550 | 1.142415 |
| 4 | 26,745,848 | 26,745,849 | 11,072,828,175,384,140 | 1.107283 |
| 5 | 26,746,139 | 26,746,140 | 11,431,726,081,318,150 | 1.143173 |
| 6 | 26,746,435 | 26,746,436 | 11,011,733,042,269,290 | 1.101173 |
| 7 | 26,748,817 | 26,748,818 | 11,349,796,244,354,000 | 1.134980 |
| 8 | 26,749,413 | 26,749,414 | 10,994,913,434,618,710 | 1.099491 |
| 9 | 26,750,306 | **26,750,308** | **8,678,091,405,638,130** | **0.867809** |
| 10 | 26,751,496 | **26,751,497** | **9,050,530,991,561,710** | **0.905053** |
| 11 | 26,752,986 | **26,752,987** | **9,271,774,321,361,920** | **0.927177** |

Every one of the 22 txs is `from 0x6d3b…e6e6`, `to 0xad88…ee79` (the in-scope WithdrawManager), with
two selectors only — `0x103cd6c8` (propose, topic `0x07695b29…`) and `0xdaf635de` (apply, topic
`0x9a1f74ae…`) — and sequential nonces in propose/apply pairs (27,221/27,222, 27,223/27,224,
27,229/27,230, 27,235/27,236, 27,247/27,248). The propose→apply gap is **1–2 blocks**.

FALSIFIED (recorded at s109/s110 and repeated in the brief): *"the fee moved twice, 26,748,818 /
26,749,414, and has been unchanged since 26,749,414"*. Rows 9–11 are after that date and the current
value was set at **26,752,987**. Moves 1–6 predate the s109 window and were never enumerated either.

OBSERVED: the fee range over ~7.3 days is **0.867809 % – 1.143173 %** (27.5 bp span), tuned
**eleven times in 54,323 blocks ≈ 1.5×/day**. OBSERVED: **five of the eleven** moves (rows 7–11) fall
inside the wall interval `[26,748,387, 26,754,244]`. The *reason* for the tuning is **UNKNOWN** —
and note the direction is counter-intuitive for wall relief (a lower fee raises the liquidity needed
for a given payout, `X = ceil(idle/(1−fee))`), so "the operator cuts the fee to relieve the wall" is
**not** supported; it is left as an open question, not a hypothesis I can test read-only.

**Why no tick caught it:** the per-tick PARAM watch is a **two-point** comparison (baseline vs head).
Rows 9–11 all happened before the s110 baseline was written at 26,753,900, so the baseline captured
only the final value and every later tick read `drift=0` — correct, and blind. Raw:
`findings/snapshots/s114-20270101T0202Z/fee-logs-wide.txt`, `fee-logs.txt`, `fee-series.txt`.

## 5. Not measured this tick (recorded as NOT MEASURED — never as flat, rule 102)

- **Second clock** — not re-run; the wall-clock leg stands as measured on the s109 event.
- **Authority probe** — not due (next due **s116**, 3-tick cadence from s113).
- **stETH bound re-bisect** — not run: the fee at every stETH bisect pin in this tick and s113 is the
  *current* `9,271,774,321,361,920`, so the identity measured at s113 is valid at the live fee. The
  three intermediate fees (§4) were never used as a bisect pin because no per-lane row was taken in
  those blocks.
- **Preregs** — not re-run, not re-recorded (rule 98).

## 6. Method rules added (binding, extends the set to 147)

**146 — a two-point parameter watch cannot enumerate moves; use the contract's own events.** A
baseline-vs-head comparison returns `drift=0` whenever the parameter *ends* where it started, and
returns one `PARAMDRIFT` line no matter how many times it moved in between. Here the fee moved **11**
times in 7 days while every tick reported `drift=0` correctly, and the recorded history claimed **2**.
Instrument: `eth_getLogs` on the owning contract over the interval (topic-filtered, chunked) is one
cheap call per few thousand blocks and yields the exact series with block, tx and sender. Corollary:
a per-pin measurement that reads the parameter **at its own pin** stays valid (our harnesses do), but
any *narrative* of the form "unchanged since block N" must be derived from events, not from samples.

**147 — an intermittent mode must be reported as an oscillation with dated edges, never as a
contiguous window.** The USDC lane's `WALL-CLOSED` mode was described as an episode spanning
`[26,748,387, 26,754,244]`; a single probe at 26,751,300 inside that range reads `mw-payable`, so the
episode does not exist as stated. Two dated transitions bracket a *sample*, not a *regime*. Report
each closed→open and open→closed edge with its own bisect (the committed
`usdc-wall-flip-bisect.py` does one per run), and state the *held* interval only from the latest edge
forward ("open 26,754,245, held ≥77 blocks to 26,754,322").

## 7. Status

- **NOT PAYABLE. S28 stands.** Both results are third-party-vault / parameter-monitoring facts; no
  IPOR invariant leg moved (`surplus`, `coverage`, `pause`, `wiring`, `float` all unchanged to the wei).
- Two recorded claims are **falsified and corrected**: "fee moved twice" (→ eleven, dated) and
  "USDC WALL-CLOSED unchanged to the wei" (→ lifted at 26,754,245; the mode oscillates).
- Next tick (s115): (a) alarm set + `param-watch.py`, **plus** a `eth_getLogs` fee-delta check over
  `[last_checked, head]` (rule 146) so intermediate moves are counted, not just endpoint drift;
  (b) per-lane row at `blockNumber−1` against the new s114 USDC baseline (`mw-payable`,
  `X_obs = mw = 90,595,629,171`, `residual +79,220,433,214`, `idle 11,269,727,707`) — and treat any
  mode change as an oscillation edge to be bisected (rule 147), not a baseline break to be re-pinned
  silently; (c) authority probe due **s116**; (d) do not re-open S140/M-498..M-502, the falsifier
  chain, the freeze class, or the surplus residual.
