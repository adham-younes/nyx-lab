# S140 — s113: alarm set green, authority probe unchanged on two lenses, and the "double step" at 26,754,121 is a MISSED SLOT (per-second accrual, wei-exact)

tick s113 · 2027-01-01T01:42Z · head at start **26,754,203** (`0x1983c9b`) · mode `post_window_readonly`
· read-only (`eth_call` / `eth_getCode` / `eth_getBlockByNumber` / `eth_getLogs` single-block only,
**no tx sent**, no fork, no gate op)

Verdict: **NOT PAYABLE; S28 stands.** The prescribed alarm set is green, the authority probe is due and
is **unchanged on two independent lenses**, and the one thing this tick found — an apparent **double
accrual step** in the stETH AM vault's `totalAssets` at block 26,754,121 — is **falsified as a discrete
event**: that block is a **24-second slot** (one skipped slot) and the vault's accrual is a **per-second**
rate. Under the per-second model the 93-interval span closes to **−38 wei**; under the per-block model it
leaves a phantom residual of **+1.000 step** (2,292,543,242,962 wei). Method rules 144/145 are added.

---

## 1. OBSERVED/M-498 — standing watch: all six terms 0, WIRING GREEN, coverage identical to s112

```
bash findings/harness/standing-watch.sh s113
impl    rc=0  wiring  rc=0  pause   rc=0  soap    rc=0  emerg   rc=0
WATCH 0x1983c9d | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0 emerg_not_owner=0
stETH supply=26.099860015917816652 float=0.025633425915716737 AM=31.422573670416569515 LP=30.376436836956372046 coverage=1.035283x rate=1.163854396859996611
weETH supply=0.438684912160995870 float=0.486320372188819783 AM=0.000000000000000000 LP=0.486320372188819783 coverage=1.000000x rate=1.108586957762390199
USDC  supply=70196.480104 float=2750.208094 AM=90595.492175 LP=92637.060788 surplus=708.639481 coverage=1.007650x
USDT  supply=12839.637171 float=751.222950 AM=17204.677432 LP=17057.314492 surplus=898.585890 coverage=1.052680x

# SUMMARY 24 paused / 52 not-paused of 76 state-changing selectors; 7 not present in impl compare set
WIRING GREEN - every pointer matches the S2/S20 baseline
```

WATCH pin `0x1983c9d` = **26,754,205**. Both legacy `surplus` invariants **byte-identical to s65..s112**
(USDC `708.639481`, USDT `898.585890`). Coverage **identical to s112 on all four lanes**
(`1.035283x` / `1.000000x` / `1.007650x` / `1.052680x`) and `float` bit-identical to s112
(`0.025633425915716737`) — no rebase since 26,750,230, so the coverage numerator has no new term.

Raw: `findings/snapshots/watch-s113-20270101T0142Z/` (impl, wiring, pause, soap4, emergency, SUMMARY).

## 2. OBSERVED/M-499 — `param-watch.py`: **drift=0, new=0** over 75 keys; fee unchanged ⇒ no re-bisect

```
RPC=https://eth.drpc.org python3 findings/harness/param-watch.py
   withdrawManager.getWithdrawFee                           9271774321361920
PARAM 0x1983c9e | keys=75 drift=0 new=0
```
Re-run at `0x1983cb0` after the per-lane row: `PARAM 0x1983cb0 | keys=75 drift=0 new=0` (same verdict).

Fee `9,271,774,321,361,920` = **0.927177 %** — **4th identical read** (unchanged since 26,749,414,
~4,800 blocks) ⇒ **no re-bisect** (rule 90). Raw: `findings/snapshots/s113-20270101T0142Z/param.txt`.

## 3. OBSERVED/M-500 — per-lane bound row at 26,754,204: stETH residual 0 (7th bit-identical), USDC still WALL-CLOSED

```
RPC=https://eth.drpc.org python3 findings/harness/fee-edge-four-pool.py 26754204
# TABLE (quote the per-lane lines, never this row)
stETH    2253863002827023955  31422573670416569515   2274955880340597205         0     92.8272    0.9272
weETH                      0                     0                     0         0           -    0.9272
USDC             11269419830           90595492175           11269424081-105461118     87.5607    0.9272
USDT             11116675375           17204677432           172046774325983966154     35.3857    0.9272
```

- stETH — `idle 2,253,863,002,827,023,955` and `X_obs 2,274,955,880,340,597,205` **bit-identical to
  s109, s110, s111 and s112** ⇒ **7th live confirmation of S110/M-396**; residual **0**, next
  `BALANCE_EXCEEDED`, `X_obs − idle = 21,092,877,513,573,250` identical; `f* 92.8272 %` vs live
  `0.9272 %` ⇒ **91.9000 pp below**.
- USDC — **still WALL-CLOSED**: `idle 11,269,419,830`, `mw 90,595,492,175`, `X_obs 11,269,424,081`,
  residual **−105,461,118** all **unchanged to the wei** vs s109..s112, `next fails: ERC20: transfer
  amount exceeds balance` ⇒ rule 135 not triggered (no flip back).
- USDT — `mw-payable`, `X_obs == mw = 17,204,677,432` (s112 `17,204,684,045`; **−6,613 over 100 blocks**
  = −66.13/blk, continuous with s111→s112's −65.48/blk and s110→s111's −66.11/blk ⇒ **drift, not a
  step**, rule 139 satisfied by continuity on three consecutive spans).
- weETH — `0 / 0 / 0` (empty vault, unchanged). `NAV == mw` on all four lanes.

Raw: `findings/snapshots/s113-20270101T0142Z/per-lane.txt`.

## 4. OBSERVED/M-501 — authority probe (due at s113): **unchanged on two independent lenses**

(a) The due lens, `withdraw-manager-authority.py`, at **26,754,209**:

```
RPC=https://eth.drpc.org python3 findings/harness/withdraw-manager-authority.py
# withdraw-manager-authority rpc=https://eth.drpc.org block=26754209 mgr=0xad88f84c152f9a65f71472235f9e8f3f63abee79
A. code size = 8872 bytes ; EIP1967 impl = 0x0 (empty)
```

Normalised `diff` against the s110 snapshot (`block=` masked): **empty** ⇒ byte-identical except the
block number ⇒ role **902** membership unchanged, the **9-of-28** gated-selector map unchanged, no
membership event, **no crawler** (rule 84).

(b) The second lens, `access-manager-role-census.py`, at **26,754,207**, diffed against its s85 baseline
(`findings/snapshots/s85-20261230T0443Z/am-role-census.raw`, block **26,740,816** — **13,391 blocks**
earlier): **6 diff lines total, all in section E** (the binary-search window and its step count
`24 → 23`). Role parameters, the 16-candidate `hasRole` matrix, the in-scope `authority()` negative on
12/12 contracts, the genesis log decode and section F (`no AccessManager event in the window (membership
/graph unchanged for 2000 blocks)`) are **identical**.

⇒ Two harnesses, 13,391 blocks apart, agree: **the authority graph has not moved since 2026-12-30.**

Raw: `findings/snapshots/s113-20270101T0142Z/authority-withdraw-manager.txt`, `authority.txt`.

## 5. OBSERVED/M-502 — the apparent "double accrual step" at 26,754,121 is a **MISSED SLOT**, and the accrual is **per-second**

Shaping the stETH `mw`/`totalAssets` series forward from the s112 anchor exposed one block whose
`totalAssets` delta is **exactly twice** the per-block constant:

```
RPC=https://eth.drpc.org python3 findings/harness/am-nav-step-shape.py 26754103 26754104 26754105 26754203 26754204 26754205
  26754103     31422577329250363903   2008245627150383114129 181801715964240086783965   2844611436591447877984
  26754104     31422577293379444350   2008245624857839871130 181801715964240086783965   2844611436591447877984
  26754105     31422577257508524797   2008245622565296628130 181801715964240086783965   2844611436591447877984
  26754203     31422573706287489068   2008245395603515571171 181801715964240086783965   2844611436591447877984
  26754204     31422573670416569515   2008245393310972328171 181801715964240086783965   2844611436591447877984
  26754205     31422573634545649963   2008245391018429085171 181801715964240086783965   2844611436591447877984
```

Per-block deltas over the full scan (`am-nav-step-shape.py 26754106 … 26754199`, 94 pins, raw
`mw-shape-steth-scan.txt`) are constant at `dTA = 2,292,543,243,000` (±1) **except one block**:

```
26754120->26754121 dTA=4,585,086,485,999 dMW=71,741,839,106   <== ANOMALY
total pins: 94 ; distinct totalSupply values: 1 ; distinct shares(treasury) values: 1
```

`totalSupply` and `shares(treasury)` are **bit-identical at all 94 pins**, so this is a pure
`totalAssets` move, and `4,585,086,485,999 = 2 × 2,292,543,242,999.5` exactly.

**(a) The block is a 24-second slot, and there is no transaction to attribute.**

```
block 26754121 0x1983c49 ; ts 1798766723 ; txs 312
txs touching vault: 0
stETH Transfer logs: 1  (0xb8f65932… -> 0x10afa7fa…, 45,286,637,856, unrelated addresses)
wstETH Transfer logs: 0
```

The previous block's timestamp is `1798766699` ⇒ **dt = 24 s**, i.e. one slot was missed
(post-Merge Ethereum produces a 24 s inter-block gap when a slot is skipped). Raw:
`findings/snapshots/s113-20270101T0142Z/step-26754121.txt`.

**(b) The accrual is a per-second rate; the per-block constant is 12 s × that rate.**

Over the 93 intervals 26,754,106..26,754,199 there are only **three distinct `(dTA, dt)` pairs** — one
24 s pair and the 12 s pairs `2,292,543,242,999` / `2,292,543,243,000` — and **exactly one** non-12 s
interval, the anomaly above:

```
distinct dTA/dt (wei/s): [191045270249.917, 191045270249.958, 191045270250.0]
non-12s intervals: [(26754120, 26754121, 24, 4585086485999)]
```

The span closes to the wei under the **per-second** model and leaves a **phantom step** under the
per-block model:

| model | prediction over 93 intervals | observed | residual |
|---|---|---|---|
| per-second: `191,045,270,250 × 1,128 s` | 215,499,064,842,000 | 215,499,064,841,962 | **−38 wei** |
| per-block: `93 × 2,292,543,243,000` | 213,206,521,599,000 | 215,499,064,841,962 | **+2,292,543,242,962 wei = 1.000 step** |

Raw: `findings/snapshots/s113-20270101T0142Z/step-26754121-span.txt`, `step-26754121-time.txt`.

**(c) The rate reconciles M-446 exactly.** `191,045,270,250 × 12 = 2,292,543,243,000` (the per-block
constant, identity), and on `totalAssets = 2,008,245,393,310,972,328,171`:

```
191,045,270,250 × 31,536,000 (365 d)   = 6,024,803,642,604,000,000  -> 0.300003 %/yr
191,045,270,250 × 31,557,600 (365.25 d) = 6,028,930,220,441,400,000 -> 0.300209 %/yr
```

M-446's stETH figure **0.300001 %/yr** is the 365-day annualisation of this same per-second rate; the
**2 ppm** gap between `0.300003` and `0.300001` is `totalAssets` drift over the ~11,000 blocks between the
two pins (0.3 %/yr × 2.5 d ≈ 0.002 %), not a second rate ⇒ M-446 stands, and its constant was
**12 s × rate**, not an independent per-block property.

Cross-pin sanity (same normalisation): s112's `mw` at 26,754,104 `31,422,577,293,379,444,350` → s113's at
26,754,204 `31,422,573,670,416,569,515` falls `3,622,962,874,835` = **101 steps − 18 wei** for a **100-block**
span, i.e. **100 blocks + the one skipped slot** — the same +1-step artefact, closed by the same fact.

**Scope note (OBSERVED):** this is a third-party Fusion PlasmaVault's own management-fee accrual, seen
through `totalAssets`/`maxWithdraw`; it is not an IPOR entry point and moves no IPOR term. It changes the
**instrument**, not the verdict.

## 6. Not measured this tick (recorded as NOT MEASURED — never as flat, rule 102)

- **Second clock (`lido-oracle-clock.py`)** — not re-run. The wall-clock leg stands as measured on the
  s109 event (latency 1,308 s inside `[1296,1380]`; block projection overshot by 23 blocks).
- **Fee re-bisect** — not run: the fee did not move (rule 90).
- **Preregs** — not re-run and not re-recorded (rule 98).

## 7. Method rules added (binding, extends the set to 145)

**144 — a per-block constant from a TIME-based accrual is only valid at 12 s block spacing; normalise by
elapsed seconds before calling a deviation a step.** The stETH AM vault's accrual is `rate × Δt`; one
skipped slot made a block's delta exactly `2×`, and extrapolating the per-block constant across the span
manufactured a residual of **+1.000 step** (2,292,543,242,962 wei) that reads exactly like a discrete
operator event. The per-second model closes the same span to **−38 wei**. Test: two `eth_getBlockByNumber`
timestamps plus the ratio `dTA/dt` over ≥20 intervals — if `dTA/dt` is constant and one interval has
`dt = 24`, the "step" is a missed slot. This extends rule 143: `floor(TA×shares/supply)` remains the
discriminator **at a pin**, but a constant **rate** is not a valid extrapolator across a span.

**145 — a step with ZERO transactions touching the vault in its own block is evidence FOR a
time-based accrual, not an unexplained event.** The naive prior is "a discrete step must have a tx"; here
block 26,754,121 has **312 txs and none touches the vault** (and the only stETH `Transfer` in the block is
between two unrelated addresses). A quantity that is a function of `block.timestamp` needs no caller, so
the absence of a tx is a positive discriminator for time-proportional accrual — check the timestamp
before spending a tick hunting a transaction (contrast M-491, where a *real* flow did have exactly one
touching tx).

## 8. Status

- **NOT PAYABLE. S28 stands.** Nothing in this tick moves the payability chain: the alarm set is green,
  the authority graph is unchanged on two lenses, and the one candidate event is a missed slot.
- **No open hypothesis, no open UNKNOWN, no open structural class.** A new class must be NAMED first,
  must SPAN functions, and must enumerate every route out of the property (rule 126).
- Next tick (s114): (a) per-tick alarm set + `param-watch.py`; (b) per-lane row at `blockNumber−1`;
  (c) shape any lane whose `mw` moved — and **now normalise by elapsed seconds** (rule 144), not by
  block count; (d) authority probe next due **s116** (3-tick cadence from s113); (e) fee re-bisect only
  on a fee move (rule 90, scan-then-bisect rule 137); (f) do not re-open S139/S140, the falsifier
  chain, the freeze class, or the surplus residual.
