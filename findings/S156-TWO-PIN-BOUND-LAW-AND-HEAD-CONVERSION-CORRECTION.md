# S156 — the stETH instant-withdraw bound is a two-pin law in `(idle, fee)` at a *frozen* `idle`, and the s128 head decimal is a hand-conversion error

Tick s129, 2027-01-02T01:22Z start (sandbox clock), head at start **26,761,245** (`0x198581d`) on
`https://eth.drpc.org`, head **26,761,251** (`0x1985823`) at 2027-01-02T01:22:59Z with three independent RPCs
agreeing (drpc / publicnode / mevblocker). Every measurement below is read-only (`eth_call`, `eth_getLogs`,
`eth_getBlockByNumber`) plus Sourcify-free local derivation. **No transaction was sent.** Stage
`post_window_readonly` (grant `G-5c3e21e6a836` expired 2026-12-25T04:45Z; `findings/RENEWAL-REQUEST.md`).

Labels: **OBSERVED** = raw output reproduced by the printed command; **INFERRED** = derived from observed
numbers with the derivation shown; **HYPOTHESIS** = not established; **UNKNOWN** = not measured.

**Result in one line.** At two pins 2,244 blocks apart the stETH lane's `idle` is **byte-identical**
(`2,253,447,329,580,800,809`) while the fee moved **twice** (`0.830090 % → 0.781879 % → 0.759647 %`); the
instant-withdraw bound `X_obs` tracks the fee **exactly** — residual **0** against
`ceil(idle/(1−fee))` at *both* pins — and the whole move of the bound
(`−1,612,932,380,727,576` wei) is reproduced by the closed form `idle·Δfee/((1−f_A)(1−f_B))` to
**1.0 (ratio 0.9999999999999996)**. The bound is a function of the fee **at the pin**, never of the head fee.
**NOT PAYABLE; S28 stands.**

---

## 0. Alarm set (run first, rule 107) — green

`bash findings/harness/standing-watch.sh s129`:

```
impl    rc=0
wiring  rc=0
pause   rc=0
soap    rc=0
emerg   rc=0
WATCH 0x1985820 | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0 emerg_not_owner=0
stETH supply=26.099860015917816652 float=0.025635320984763933 AM=31.437978623024142194 LP=30.391843684632991933 coverage=1.035265x rate=1.164444700703282496
weETH supply=0.438684912160995870 float=0.486320372188819783 AM=0.000000000000000000 LP=0.486320372188819783 coverage=1.000000x rate=1.108586957762390199
USDC  supply=70196.480104 float=2750.208094 AM=90603.845931 LP=92645.414544 surplus=708.639481 coverage=1.007649x
USDT  supply=12839.637171 float=751.222950 AM=17205.360703 LP=17057.997763 surplus=898.585890 coverage=1.052678x
# SUMMARY 24 paused / 52 not-paused of 76 state-changing selectors; 7 not present in impl compare set
WIRING GREEN - every pointer matches the S2/S20 baseline
```

- **OBSERVED** — five sub-probes `rc=0`, all six alarm terms `0`, pause **24/52 of 76**, `WIRING GREEN`, both
  legacy `surplus` invariants **byte-identical to s65..s128** (`708.639481` / `898.585890`).
- **OBSERVED** — `RPC=https://eth.drpc.org python3 findings/harness/param-watch.py` →
  `PARAMDRIFT withdrawManager.getWithdrawFee: 9271774321361920 -> 7596474129096220`,
  `PARAM 0x1985820 | keys=75 drift=1 new=0` — the drift is the **already-recorded** s125 move (rule 180), so
  **0 new moves**.
- **OBSERVED** — `python3 findings/harness/fee-event-series.py` →
  `FEE-SERIES 26761249 | withdraw_fee_moves=0 | request_fee_moves=0 | last_withdraw_move=26760429 | window=[26761156, 26761249] | events=0`
  ⇒ fee **0.759647 %** held **≥820 blocks** since 26,760,429 (value + block + move count, rule 146).
- **OBSERVED** — `pycryptodome` **and** `requests` absent again (**13th** consecutive tick, s117..s129);
  installed before the alarm set (`Crypto 4.8.1`, `requests 2.34.2`).
- **OBSERVED (drift, not an event)** — stETH `AM` and `LP` both fell by exactly `3,409,392,452,039` wei between
  `0x1985820` and this tick's read, with `float` and `supply` **unchanged** ⇒ the rate moved
  (`1.164444700703282496` vs s128 `1.164444831332046403`) with **0 wei unattributed**: the step is the
  out-of-scope vault's own NAV (rule 139 shape, continuous), not a pool event.

## 1. OBSERVED/M-571 — per-lane instant-withdraw bound, two pins, one variable

```
RPC=https://eth.drpc.org python3 findings/harness/fee-edge-four-pool.py 26759000   # pin A
RPC=https://eth.drpc.org python3 findings/harness/fee-edge-four-pool.py 26761244   # pin B
```

→ `findings/snapshots/s129-20270102T0122Z/per-lane-bound-26759000.txt` and `.../per-lane-bound-26761244.txt`

| lane | pin | idle | mw | X_obs | model `ceil(idle/(1−fee))` | residual | implied fee vs global | mode |
|---|---|---|---|---|---|---|---|---|
| stETH | 26,759,000 | 2,253,447,329,580,800,809 | 31,438,059,766,564,500,707 | 2,272,309,550,072,852,906 | 2,272,309,550,072,852,906 | **0** | global **+1 wei** | liquidity binds |
| stETH | 26,761,244 | 2,253,447,329,580,800,809 | 31,437,978,694,800,825,395 | 2,270,696,617,692,125,330 | 2,270,696,617,692,125,330 | **0** | global **+1 wei** | liquidity binds |
| weETH | 26,759,000 | 0 | 0 | 0 | 0 | 0 | — | empty (treasury holds 0 shares) |
| weETH | 26,761,244 | 0 | 0 | 0 | 0 | 0 | — | empty |
| USDC | 26,759,000 | 11,270,005,533 | 90,601,195,101 | 90,601,195,101 | 11,364,339,813 | +79,236,855,288 | n/a (cap, not liquidity) | `mw-payable` |
| USDC | 26,761,244 | 11,270,005,544 | 90,603,846,621 | 90,603,846,621 | 11,356,273,180 | +79,247,573,441 | n/a | `mw-payable` |
| USDT | 26,759,000 | 11,116,675,375 | 17,204,360,580 | 17,204,360,580 | 11,209,726,222 | +5,994,634,358 | n/a | `mw-payable` |
| USDT | 26,761,244 | 11,116,675,375 | 17,205,360,834 | 17,205,360,834 | 11,201,769,326 | +6,003,591,508 | n/a | `mw-payable` |

Fees read **at each pin** (`getWithdrawFee`, the value witness): pin A `8,300,902,705,552,310` (**0.830090 %**),
pin B `7,596,474,129,096,220` (**0.759647 %**). The fee path between the pins is the **event** series (rule 146):
`26,760,131` → `7,818,791,553,749,430` (0.781879 %), `26,760,429` → `7,596,474,129,096,220` — **two moves**,
both after pin A, both from the sole role-902 EOA `0x6d3b…e6e6` (s125 snapshot `fee-series.txt`).

**OBSERVED — the bound is a law in `(idle, fee_at_pin)`, and here `idle` is frozen.**
- `idle` is **byte-identical** at the two pins (`2,253,447,329,580,800,809`), so nothing but the fee changed.
- `X_obs` equals `ceil(idle/(1−fee))` **exactly at both pins** (residual 0), and the implied fee recovered from
  `X_obs` is the global fee **+1 wei** at both — the +1 is the `ceil` (rule: the inverse of a ceil recovers the
  next integer), so there is **no per-lane fee override** on the stETH lane.
- The bound moved by **−1,612,932,380,727,576** wei when the fee fell by `704,428,576,456,090` wei
  (0.070443 pp). **INFERRED (closed form, checked to 1.0):**
  `ΔX = idle·Δfee/((1−f_A)(1−f_B))` → computed `1,612,932,380,727,576`, ratio **0.9999999999999996**.
- The sign is the counter-intuitive one and it is correct: the fee is taken **out of** the payout, so a **lower**
  fee needs **less** gross `X` to consume the same `idle` (`X = ceil(idle/(1−f))` decreases in `f`). This is the
  same direction that makes "the operator cuts the fee to relieve the wall" unsupported (s114/M-506) — a cut
  **shrinks** the instant-withdraw headroom, it does not widen it.
- The share cap `mw` moved **−81,071,763,675,312** wei between the pins (out-of-scope vault NAV) but `mw/X ≈
  13.84`, so the cap never binds; `NAV == mw` on all four lanes at both pins.

**INFERRED — the USDC/USDT `mw-payable` mode is not a fee artefact.** Both lanes read `X_obs == mw` at *both*
pins, i.e. across a 0.0704 pp fee change, so the mode is a property of the out-of-scope vault's *instant*
liquidity (its markets can be drained in the same call), not of the fee. USDC's `mw-payable` interval extends
from its dated edge 26,754,245 (s114/M-505) to ≥26,761,244, **≥6,999 blocks**, with USDT `mw-payable` at both
pins. No in-scope user-facing consequence: `maxWithdraw` being payable is *more* liquidity, never less.

## 2. OBSERVED/M-572 — record correction: s128's head decimal is a hand-conversion error

`s128` recorded *"head at start 26,762,434 (`0x19857c2`)"*. The two halves disagree:

```
python3 -c "print(hex(26762434), int('0x19857c2',16))"   ->  0x1985cc2  26761154
eth_getBlockByNumber 0x19857c2 -> number 0x19857c2 = 26,761,154  ts 1798851803 = 2027-01-02T01:03:23Z
```

- **OBSERVED** — `0x19857c2` **is** 26,761,154 and its timestamp `2027-01-02T01:03:23Z` is exactly s128's stated
  tick start, so the **hex is authoritative** and the decimal is wrong by **+1,280 blocks**.
- **OBSERVED** — the decimal `26,762,434` is `0x1985cc2`, a block that **did not exist** at tick start and does
  not exist now (head `26,761,251` at 01:22:59Z, three RPCs agreeing). It was never the head.
- **OBSERVED** — the error is confined to the head line: the mint block is printed by the harness in both bases
  and is consistent (`26,757,397` = `0x1984915`, ts `2027-01-01T12:25:35Z`), and an automated sweep of every
  `decimal (0xhex)` pair in `findings/S13*.md` … `S15*.md` and `brief.txt` finds **one** genuine mismatch — this
  head line (the three S133 hits are block-hash prefixes, not block numbers).
- **INFERRED** — no measurement is affected (every pin in the record is quoted in decimal from `eth_call` and
  `eth_getLogs` output, not converted), but **any narrative that dated an event by "N blocks before the s128
  head" is short by 1,280 blocks (~4.3 h)**. Corrected value: head at s128 start = **26,761,154**.

## 3. Method rules (binding, extends the set to 188)

**(187) A hex/decimal pair typed into a record is a measurement — convert it with one expression, never by
hand.** `0x19857c2` became `26,762,434` in the s128 record (true value `26,761,154`); the error is invisible
because both halves look plausible, and it silently shifts every block offset derived from it. Print both bases
from the same expression (`f"{b} ({hex(b)})"`) and, when auditing, recompute the pair rather than eyeballing it.
A "head" decimal that lies **ahead of the observed head** is proof of a conversion error, not of a faster RPC
(three endpoints agreed to within one block).

**(188) A bound whose `idle` is frozen across two pins is a single-variable experiment — use it.** When `idle`
is byte-identical at pins A and B, every change in `X_obs` is attributable to the fee alone, and the closed form
`ΔX = idle·Δfee/((1−f_A)(1−f_B))` must reproduce the step to the wei; a residual in `X_obs` at *both* pins plus
an exact `ΔX` is a two-point **law**, not a coincidence. Corollary: recover the fee from `X_obs` at every pin
(`implied = 1 − idle/X_obs`-inverse) — an implied fee that differs from `getWithdrawFee()` by more than the
`ceil` would be a per-lane override, and that is now refuted for stETH.

## 4. Not measured this tick (recorded, never "flat")

- second clock (`lido-oracle-clock.py`) — not re-run s115..s129 (15 ticks).
- authority probe — last measured s127, next due **s130** (3-tick cadence, rule 84).
- preregs — not re-recorded (rule 98).
- the 11 inner `MorphoFlashLoanFuse` actions at 26,757,397 — vault-internal, out of scope, does not gate a verdict.
- venue SELECTOR and B-reachability at historical blocks — declared out of scope / two pins, both no.

**NOT PAYABLE; S28 stands.** Every number above is a read of in-scope lane state (`AmmTreasury*` proxies,
`WithdrawManager.getWithdrawFee`) plus the out-of-scope AM vaults' own `idle`/`mw`/NAV; no in-scope invariant
was violated, no privileged path was exercised, and the one open measurement item (the per-lane row after the
26,757,377 rebase) is now closed with residual 0 at two pins.
