# S144 — s117: the withdraw fee does **not** track the lane's wall — measured on all 32 move rows. The fee's entire admissible band moves the treasury's exit by **0.0255 % of the wall**, and at **32/32** moves the live fee sat **+91.74 … +92.01 pp below** the crossing `f*`

tick s117 · 2027-01-01T03:04Z · head at start **26,754,615** (`0x1983e37`) · read-only
(`eth_call` / `eth_getBlockByNumber` / `eth_getLogs`, **no tx sent**, no fork, no gate op) · mode
`post_window_readonly`

Verdict: **NOT PAYABLE; S28 stands.** The alarm set is green (§1), the authority probe (due this tick) is
unchanged on membership (§3), and the per-lane bound row extends the recorded baselines (§4). The tick's
work item is the **correlation test** S142/s115 queued and S143/s116 left open: for each of the 32 dated
withdraw-fee moves, read the lane's state **at that move's block** and test the one falsifiable statement
available — *does the fee track the wall?*

**Answer: no, and not merely "no correlation" — the fee cannot do what the story requires.** The whole
observed fee band `[0.819970 %, 1.143173 %]` raises the treasury's withdrawable amount `X` by at most
**7,429,696,138,538,532 wei (0.007430 stETH)** against a wall of **29,149,235,760,178,243,116 wei
(29.149 stETH)** — **0.0255 %** of the wall — and at every one of the 32 moves the live fee was
**+91.735787 … +92.012129 pp** below the lane's crossing fee `f*`, i.e. the binding term was `idle`, never
the fee (M-516, M-518).

---

## 1. Alarm set (per-tick, rule 102 — every leg executed, none inferred)

`bash findings/harness/standing-watch.sh s117` → `findings/snapshots/watch-s117-20270101T0304Z/`
(raw in `findings/snapshots/s117-20270101T0304Z/standing-watch.log`):

```
WATCH 0x1983e3a | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0 emerg_not_owner=0
stETH supply=26.099860015917816652 float=0.025633425915716737 AM=31.422558819855874650 LP=30.376421986395677186 coverage=1.035283x rate=1.163853827869945101
weETH supply=0.438684912160995870 float=0.486320372188819783 AM=0.000000000000000000 LP=0.486320372188819783 coverage=1.000000x rate=1.108586957762390199
USDC  supply=70196.480104 float=2750.208094 AM=90595.922331 LP=92637.490944 surplus=708.639481 coverage=1.007650x
USDT  supply=12839.637171 float=751.222950 AM=17204.650323 LP=17057.287383 surplus=898.585890 coverage=1.052680x
# SUMMARY 24 paused / 52 not-paused of 76 state-changing selectors; 7 not present in impl compare set
WIRING GREEN - every pointer matches the S2/S20 baseline
```

- **OBSERVED** — all five sub-probes `rc=0` (`impl`, `wiring`, `pause`, `soap`, `emerg`), printed pin
  `0x1983e3a` = **26,754,618**; pause **24 paused / 52 not-paused of 76** with **0 DISAGREE**.
- **OBSERVED** — both legacy `surplus` invariants **byte-identical to s65..s116**
  (USDC `708.639481`, USDT `898.585890`); `float` **bit-identical** (`0.025633425915716737` — no stETH
  rebase since 26,750,230); coverage `1.035283x / 1.000000x / 1.007650x / 1.052680x` — the same four
  values as s116 (the USDT column prints `1.052680x` here vs `1.052680x`/`1.052683x` earlier ticks; it is
  a ratio rounded to 6 dp and its **absolute** legs moved, see §4).
- **OBSERVED** — per rule 152 the absolute `AM` column above belongs to the **first** sub-probe, not to the
  printed pin; it is not used for any delta in this finding (all deltas here are from explicitly pinned
  re-reads).

`RPC=https://eth.drpc.org python3 findings/harness/param-watch.py` → `.../s117-.../param.txt`:

```
PARAM 0x1983e38 | keys=75 drift=0 new=0
```

- **OBSERVED** — pin **26,754,616**; `withdrawManager.getWithdrawFee` = `9,271,774,321,361,920`
  (**8th** identical head read; S142 read the same value 208 blocks earlier).

`python3 findings/harness/fee-event-series.py` (cursor → head) → `.../s117-.../fee-event-series.txt`:

```
# fee-event-series manager=0xad88f84c152f9a65f71472235f9e8f3f63abee79 window=[26754409, 26754624] head=26754624 log_rpc=https://rpc.mevblocker.io chunk=3000
FEE-SERIES 26754624 | withdraw_fee_moves=0 | request_fee_moves=0 | last_withdraw_move=NONE | window=[26754409, 26754624] | events=0
```

- **OBSERVED** — **0** fee-update events over `[26,754,409, 26,754,624]` = **216 blocks**, so the withdraw
  fee has now held **≥ 1,809 blocks** since 26,752,987 (quoted as a **COUNT**, rule 146; the census was
  calibrated against the S141 rows at s116 and is unchanged).

## 2. THE WORK ITEM — the correlation test, 32 rows, one per move

New committed instrument `findings/harness/fee-wall-correlation.py`
(`RPC=https://eth.drpc.org python3 findings/harness/fee-wall-correlation.py`; default series
`findings/snapshots/s115-20270101T0222Z/fee-series-corrected.txt`, 32 `WD_FEE` rows). For every move
block it reads the fee **at that block** (the value witness) and, per lane, `idle = asset.balanceOf(AM)`,
`mw = AM.maxWithdraw(treasury)`, `model = ceil(idle·1e18/(1e18−fee))` (S94/M-339) and the crossing
`f*` (S110). Raw output: `findings/snapshots/s117-20270101T0304Z/fee-wall-correlation.txt`.

**Calibration first (rule 149).** At block **26,754,500** the reader reproduces s116/M-515 **to the wei**:
fee `9271774321361920`, stETH `idle 2253863002827023955`, `mw 31422562980882542776`,
`model 2274955880340597205` → `CALIBRATION MATCHES s116/M-515 to the wei`. And the fee read at the block
equals the event's `value_after` on **32/32** rows — the count witness (events) and the value witness
(`eth_call`) agree, so the series used as input is sound.

**OBSERVED — the lane's state at each move (stETH lane):**

| quantity | measurement over the 32 rows |
|---|---|
| `idle` | **11 distinct values**, `2,225,970,955,420,390,693 … 2,253,863,002,827,023,955` (band **1.253 %** of the max), changed on **10/31** consecutive pairs |
| `mw` | **32 distinct values**, `31,387,420,033,676,987,919 → 31,429,162,258,216,377,972` (+41,742,224,539,390,053 over the window) |
| `f*` | `928,272,016,135,926,748 … 928,322,065,394,184,924` (92.8272 … 92.8322 %) |
| `d* = f* − fee` | **`+91.735787 pp … +92.012129 pp`** — never closer than 91.7 pp |
| fee | 32 **distinct** values, `8,199,703,081,869,070 … 11,431,726,081,318,150` (0.819970 … 1.143173 %) |

**OBSERVED — the statistics** (Spearman + 20,000-shuffle permutation p; `block` is the control that
matters because `mw` drifts with NAV and `f*` is built from `mw`, so both are collinear with the calendar):

| predictor | stETH raw ρ (p) | stETH partial ρ \| block (p) | USDC raw ρ (p) | USDC partial ρ \| block (p) |
|---|---|---|---|---|
| `idle` | **−0.3326** (0.0624) | **−0.4902** (0.0056) | +0.5112 (0.0031) | +0.1620 (0.3874) |
| `mw` | +0.4619 (0.0081) | **−0.0760** (0.6851) | +0.5106 (0.0033) | +0.1262 (0.4989) |
| `f*` | +0.4971 (0.0043) | +0.4117 (0.0221) | +0.0117 (0.9486) | +0.0357 (0.8490) |
| `block` | +0.5011 (0.0036) | — | +0.5011 (0.0036) | — |

Reading of the table, stated as narrowly as the data allow:

1. **OBSERVED** — the fee's correlation with `mw` is **entirely the time trend**: raw `+0.4619` collapses to
   `−0.0760` (p = 0.69) once `block` is held fixed. A fee that tracked the share cap would survive the
   control.
2. **OBSERVED** — the fee's correlation with `f*` **does** survive partially (`+0.4117`, p = 0.0221), but
   `f* ≈ 1 − idle/mw` is dominated by `idle`, so this is the same signal as row 1 of the table, not an
   independent one: `fee` is **higher when the stETH lane's `idle` is lower** (`−0.4902`, p = 0.0056).
3. **OBSERVED** — that is the **relief direction** (a higher fee raises `X = ceil(idle/(1−fee))` when
   liquidity is scarce), so the *sign* is not the argument against the story. The argument is §2.1.
4. **OBSERVED** — on **USDC** nothing survives the control at all (`idle` +0.16 p = 0.39, `mw` +0.13
   p = 0.50, `f*` +0.04 p = 0.85), and USDC's `f*` is **86.6 pp** above the live fee — that lane is
   `mw-payable` (share cap binds, the fee is irrelevant to its exit by construction).
5. **OBSERVED** — the fee moved **19 up / 12 down** over 31 transitions while `mw` rose overall: a setter
   following a monotone wall function could not do that.

### 2.1 The decisive number: the fee's whole band is 0.0255 % of the wall

**OBSERVED** (`# MAGNITUDE` section of the same run, computed at each row's own `idle`):

```
stETH: the fee's full band [8199703081869070 , 11431726081318150] raises X by at most 7429696181388532 wei
       (0.007429696 18dp units) at the row's own idle; wall mw-model at the last row = 29149235760178243116 wei
       => the whole band is 0.0255% of the wall
stETH: d* = f*-fee over the 32 rows: min=+91.735787pp max=+92.012129pp
USDC : the fee's full band raises X by at most 37148848 wei; wall = 79193298154 wei => 0.0469% of the wall
USDC : d* = f*-fee over the 32 rows: min=+86.417377pp max=+86.740693pp
```

- **OBSERVED** — sweeping the fee across its **entire observed band** moves the treasury's withdrawable
  stETH by **0.007430 stETH**, against a liquidity wall of **29.149 stETH**. The fee is a **0.0255 %**
  instrument against a **1,392 %** deficit.
- **OBSERVED** — at **32/32** moves the live fee sat **≥ 91.73 pp below** `f*`: to make the share cap bind
  on the stETH lane the fee would have to be ~**100×** its live value (92.83 % vs 0.93 %), and even at
  `fee = 1e18` the setter range is capped there (M-510b).
- **INFERRED** — therefore *"the operator moves the withdraw fee to relieve the lane's wall"* is
  **FALSIFIED as a functional claim**: the fee cannot relieve it, in either direction, by more than
  0.03 %. Whatever the setter is responding to (a policy band, an off-chain rate, an unrelated
  heuristic), it is **not** the treasury's exit constraint.
- **HYPOTHESIS (not established, deliberately left open)** — the residual `fee ~ idle` relation
  (`−0.4902`, p = 0.0056, one of **8** tests performed on 32 points, sign consistent with relief) may be a
  liquidity-aware heuristic in the operator's script. It is **not** a vulnerability, it is not reachable by
  any non-holder (M-510: the setter is single-key), and its effect is bounded by the 0.0255 % above. It is
  recorded as a hypothesis with its p-value, **not** as a mechanism, and is **not** to be re-quoted as
  "the fee tracks the wall".
- **NOT PAYABLE** — a parameter the operator alone can set (M-510/M-510b), inside a band whose entire
  effect on the treasury's exit is 0.0255 % of the wall, is not an attack surface.

## 3. Authority probe — due this tick, membership unchanged (rule 84: no crawler)

`RPC=https://eth.drpc.org python3 findings/harness/withdraw-manager-authority.py` →
`.../s117-.../authority.txt`, pin **26,754,627**:

- **OBSERVED** — manager `0xad88f84c…ee79` is **not a proxy** (EIP-1967 impl/admin/beacon slots all
  zero, code **8,872** bytes); `authority()` → **`0xa3281cd6a4b7e4d324ba06be334861e867fa7238`**
  (code 18,539 bytes) — the same AccessManager as s115.
- **OBSERVED** — `getTargetFunctionRole(manager, updateWithdrawFee 0xdaf635de)` → **role 902**,
  `getRoleGrantDelay(902)` = **0**, `getTargetAdminDelay(manager)` = **0**, `isTargetClosed` = **0**,
  role 902's admin role = **100**.
- **OBSERVED** — **role 902 membership: `0x6d3be3f86fb1139d0c9668bd552f05fcb643e6e6` = member (1); all
  seven other candidates = 0** (manager EOA `0xb7be…3459`, router, poolsTreasury, stETH AmmTreasury,
  stETH AM vault, `0x…DeaDBeef` control, zero address). **Unchanged vs s115** ⇒ **no membership change ⇒
  no role crawler** (rule 84).
- **OBSERVED** — `canCall` and the simulated `eth_call` agree on **8/8** cells (1 ALLOWED, 7 denied); the
  denial is `0x068ca9d8` = `AccessManagedUnauthorized(caller)` carrying the caller in its data word.
  `updateRequestFee 0x103cd6c8` → role **901**; `0xdf7843ae` → role 200; 9 of 28 `PUSH4` constants are
  role-gated, the rest answer role 0.
- **UNKNOWN (recorded, not measured)** — **no candidate holds role 100** (the admin role of 902): all
  eight `hasRole(100, …)` cells read 0. The holder of the *granting* role is therefore outside the probed
  set. This is a governance-depth note, **not** a payable surface: granting requires the AccessManager
  admin key and there is **no delay** on it (`grantDelay` 0), which is a **bound the operator owns**, not
  an attacker-reachable path. Next step if it ever matters: crawl `RoleGranted(bytes32,address,uint48)`
  on the AccessManager — not this tick (rule 84 keeps the crawler for membership changes).

## 4. Per-lane bound row at `blockNumber−1` = 26,754,637

`RPC=https://eth.drpc.org python3 findings/harness/fee-edge-four-pool.py 26754637` →
`.../s117-.../per-lane.txt`:

| lane | `idle` | `mw` = NAV | `X_obs` | residual vs `ceil(idle/(1−fee))` | mode |
|---|---|---|---|---|---|
| stETH | `2,253,863,002,827,023,955` | `31,422,558,066,566,564,041` | `2,274,955,880,340,597,205` | **0** | liquidity-bound, next fails `BALANCE_EXCEEDED` |
| weETH | `0` | `0` | `0` | 0 | empty |
| USDC | `11,269,727,707` | `90,595,915,091` | `90,595,915,091` | `+79,220,719,134` | **mw-payable** |
| USDT | `11,116,675,375` | `17,204,648,948` | `17,204,648,948` | `+5,983,937,670` | **mw-payable** |

- **OBSERVED** — stETH `idle` **bit-identical to s109..s117** (**11th** confirmation of M-396) and
  `X_obs == model` residual **0** (**8th** pin of S94/M-339); `f* 92.827245 %` = **91.900068 pp** below
  the live fee; `NAV==mw` on all four lanes.
- **OBSERVED** — USDC `mw-payable`, `idle` bit-identical to s114/s116 ⇒ the 26,754,245 edge has held
  **≥ 392 blocks** (extends s116's ≥255 by 137; no new edge ⇒ no new bisect, rule 147).
- **OBSERVED** — USDT `mw` `17,204,648,948` vs s116's `17,204,657,919` over **137 blocks** =
  **−8,971 / 137 = −65.5 per block**, continuous ⇒ **drift**, not a step (rule 139).
- **OBSERVED — the signed-drift model of M-513 predicts this tick's stETH `mw` to +1,533 wei.** From the
  explicit pins `mw(26,754,500) = 31,422,562,980,882,542,776` (s116) to
  `mw(26,754,637) = 31,422,558,066,566,564,041`: observed **−4,914,315,978,735** wei over **137 slots =
  1,644 s**; the model `−2,989,243,297 wei/s × 1,644 s` predicts **−4,914,315,980,268**; **residual
  +1,533 wei** (3 × 10⁻¹¹ of the span). Implied skipped slots = **137.0000** ⇒ **0 missed slots** in this
  window, so no `2×` step to expect. This is the **first independent confirmation of M-513's sign across a
  tick boundary** and it retires any doubt about the direction: the treasury's `maxWithdraw` **falls**.
- Instrument note carried forward: the `# TABLE` summary row of `fee-edge-four-pool.py` **mis-renders**
  (columns run together) — the per-lane lines are the evidence, never the TABLE row.

## 5. What this tick did NOT measure (recorded, never as "flat")

- **second clock** — not re-run (the wall-clock leg stands: latency 1,308 s inside `[1296,1380]`, block
  projection `[26,750,253, 26,750,261]` overshot by 23 blocks). Not re-measured, not flat.
- **full-history fee series `[26,400,000, 26,600,000]`** — still **UNMEASURED** (S142 bounded it and got
  no verdict; a bounded run is not an empty one, rule 102). The measured span remains
  `[26,600,000, 26,754,624]` (61 + 32 pairs).
- **stETH re-bisect** — not run (no fee move, `idle` bit-identical ⇒ nothing to re-date, rule 90).
- **USDC bisect** — not run (no new mode edge, rule 147).
- **preregs** — not re-recorded (rule 98).
- **role-100 holder** — outside the candidate set, see §3 UNKNOWN.

## 6. Verdict

**NOT PAYABLE. S28 stands.** Nothing in this tick moves the payability chain:

- the withdraw fee is a **single-key, range-capped, operator parameter** (M-510/M-510b) whose **entire
  band** moves the treasury's exit by **0.0255 % of the wall** and which never came within **91.7 pp** of
  its crossing at any of the 32 recorded moves (M-516/M-518);
- the stETH lane's wall is a **liquidity** wall (`idle` 2.254 stETH vs `mw` 31.423 stETH, **11th**
  bit-identical reading), not a fee artefact — the fee can only move `X` by 0.0074 stETH (M-517);
- the two lanes that are not liquidity-bound are **`mw-payable`** (USDC, USDT) and their `mw` moves are
  continuous drift, not steps (rule 139).

**Method rules added: 153** (a predictor that contains the parameter under test is an identity, not a
correlation — and a correlation with a *drifting* quantity must carry a control on the calendar, because
NAV-linked series are collinear with time), **154** (before narrating *why* a setter moved, compute the
**magnitude** the parameter can move the quantity it is supposed to relieve; here 0.0255 % of the wall
retires the story in one multiplication, with no statistics needed), **155** (a "membership unknown"
becomes "membership measured" by probing the **candidate set** — and when the *granting* role has no member
in that set, say so as a bound the operator owns, not as an open attack path).
