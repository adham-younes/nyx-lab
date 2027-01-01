# S143 — s116: the stETH AM vault's per-second accrual is **negative** (−191,045,270,250 wei/s); S140/M-502 recorded the sign inverted. The fee held with **0 update events in 258 blocks** (calibrated census), and the USDC `mw-payable` edge has held ≥255 blocks

tick s116 · 2027-01-01T02:41Z · head at start **26,754,501** (`0x1983dc5`) · head at end **26,754,515**
(`0x1983dd3`) · mode `post_window_readonly` · read-only (`eth_call` / `eth_getBlockByNumber` /
`eth_getLogs`, **no tx sent**, no fork, no gate op)

Verdict: **NOT PAYABLE; S28 stands.** The alarm set is green and the rule-135 invariant legs are
byte-identical. The tick produced **one record correction, measured to the wei**:

- **The stETH AM vault's `totalAssets` FALLS at `191,045,270,250` wei/s.** S140/M-502 — and the brief
  carried forward from it — states the same magnitude as a **positive** accrual (`+191,045,270,250
  wei/s`, "0.300003 %/yr yield"). A fresh re-read of S140's **own window** closes to **+38 wei** on the
  negative model and misses by **2× the span** (`−430,998,129,683,962` wei) on the positive one. The
  magnitude, the per-second form, the missed-slot diagnosis at 26,754,121 and the 38-wei closure all
  **stand**; only the sign was wrong. The treasury's `maxWithdraw` therefore *shrinks*
  `35,870,919,553` wei per block, and the router's stored ipToken rate declines in step — which is why
  `coverage` stays at `1.035283x` while both legs fall (M-513).

Method rules **151** (a signed series must be verified against its levels) and **152** (a composite watch
has no single pin) are added. A new committed instrument (`fee-move-census.py`) implements rule 146 and
is calibrated against the recorded fee series.

**Relationship to the same-hour tick S142** (`findings/S142-WHO-MOVES-THE-WITHDRAW-FEE.md`, tick s115,
head 26,754,404): that tick corrected the *fee* record — the two selectors are **`updateRequestFee(uint256)`
`0x103cd6c8`** (event `RequestFeeUpdated` `0x07695b29…`) and **`updateWithdrawFee(uint256)` `0xdaf635de`**
(event `WithdrawFeeUpdated` `0x9a1f74ae…`), **not** a propose/apply pair, and the fee moved **32** times
over `[26,700,000, 26,754,323]`. This tick's census (§2) is re-worded accordingly: it counts the two
**update events**, not a proposal protocol, and its `0` is a statement about *both* topics over
`[26,754,323, 26,754,580]`. This tick's own finding (the accrual's **sign**) is independent of S142 and
was not measured there.

---

## 1. OBSERVED/M-511 — standing watch: six terms 0, WIRING GREEN, both surplus invariants byte-identical

```
bash findings/harness/standing-watch.sh s115
impl    rc=0  wiring  rc=0  pause   rc=0  soap    rc=0  emerg   rc=0
WATCH 0x1983dc8 | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0 emerg_not_owner=0
stETH supply=26.099860015917816652 float=0.025633425915716737 AM=31.422562909140703671 LP=30.376426075680506205 coverage=1.035283x rate=1.163853984548365082
weETH supply=0.438684912160995870 float=0.486320372188819783 AM=0.000000000000000000 LP=0.486320372188819783 coverage=1.000000x rate=1.108586957762390199
USDC  supply=70196.480104 float=2750.208094 AM=90595.833405 LP=92637.402018 surplus=708.639481 coverage=1.007650x
USDT  supply=12839.637171 float=751.222950 AM=17204.657788 LP=17057.294848 surplus=898.585890 coverage=1.052680x

# SUMMARY 24 paused / 52 not-paused of 76 state-changing selectors; 7 not present in impl compare set
WIRING GREEN - every pointer matches the S2/S20 baseline
```

WATCH pin `0x1983dc8` = **26,754,504**. Both legacy `surplus` invariants **byte-identical to
s65..s114** (`708.639481` / `898.585890`), `float` **bit-identical to s113/s114**
(`0.025633425915716737`, no rebase since 26,750,230), `coverage` identical on all four lanes to 6 dp,
pause partition and wiring unchanged. ⇒ rule-135 legs did not move.

**The absolute `AM`/`LP` columns DID move** (this is the tick's finding, §4): stETH `AM` fell
`7,066,571,151,904` wei and `LP` fell `7,066,571,151,901` wei versus s114's reading — the same fall on
both legs, so the *ratio* is stable and the ratio is what the coverage column prints.

**Pin attribution hazard, measured (rule 152).** The composite watch resolves `latest` in *each*
sub-probe, and the `WATCH 0x…` line is taken from the **last** one (`emergency.txt`), so the printed pin
is **2 blocks ahead of the drift values**:

```
# which pin produced the watch's AM column? (mw = maxWithdraw(treasury))
26754502 mw=31422562909140703671 <== s115 watch AM       (printed pin 0x1983dc8 = 26,754,504)
26754307 mw=31422569975711855575 <== s114 watch AM       (printed pin 0x1983d05 = 26,754,309)
```

Both ticks: the `[B]` drift values were read **2 blocks before** the pin printed beside them. Cross-tick
comparisons of the absolute columns are therefore only valid after normalising by elapsed seconds
(rule 144) — or, better, by re-reading the terms at explicit pins, which is what §4 does. Raw:
`findings/snapshots/watch-s116-20270101T0242Z/watch-pin-attribution.txt`.

## 2. OBSERVED/M-512 + M-514 — PARAM `drift=0` (blind by construction) and a **calibrated** fee-event census: 0 events in 258 blocks

```
RPC=https://eth.drpc.org python3 findings/harness/param-watch.py
   withdrawManager.getWithdrawFee                           9271774321361920
PARAM 0x1983dc6 | keys=75 drift=0 new=0
```

`9,271,774,321,361,920` = **7th identical head read** (S142 read the same value 94 blocks earlier). Rule
146 says that reading is correct at its two endpoints and cannot count moves, so the fee question is
answered by events — and per S142/M-508 the two topics are the **request-fee** and **withdraw-fee** update
events, not a propose/apply protocol:

```
RPC=https://rpc.mevblocker.io python3 findings/harness/fee-move-census.py 26754323 26754580
# events=0
FEE-MOVES 0 | no fee-update event in [26754323, 26754580] | unpaired=0
```

Run on the **post-correction** version of the instrument (S142/M-508 wording: `withdraw`/`unpaired`), so
the zero is a statement about both fee-update topics over 258 blocks. The first run of the day, on the
pre-correction wording, covered `[26,754,323, 26,754,510]` (188 blocks) and also read 0.

**Instrument calibration first** (against S141's authoritative series, same tool, wider window):

```
RPC=https://rpc.mevblocker.io python3 findings/harness/fee-move-census.py 26748000 26754323
# events=10
FEE-MOVES 5 | first=26748818 last=26752987 min=8678091405638130 (0.867809%) max=11349796244354000 (1.134980%)
            span=2671704838715870 wei (26.7 bp) | current=9271774321361920 @ 26752987 | pending=0
```

Exactly S141/M-506's rows **7–11** (5 moves, first apply 26,748,818, last 26,752,987, current
`9,271,774,321,361,920`, min/max `0.867809 %` / `1.134980 %`). The instrument reproduces the recorded
series to the wei, so its `0` for the s115 window is a **measured zero**, not an unmeasured one:
the fee has now held **≥1,523 blocks** since 26,752,987 with **0** moves, quoted as a count over the
window (rule 146), not as "unchanged since". `pending=0` on both runs — no proposal was in flight at
the head. Raw: `findings/snapshots/s116-20270101T0242Z/fee-census-{delta,calibration}.txt`.

New committed instrument: `findings/harness/fee-move-census.py` (chunked, topic-filtered `eth_getLogs`
on the in-scope manager over both fee-update topics; prints each event with its block, fee and tx, an
`FEE-MOVES n` summary and flags an unmatched same-value event as `PENDING`). Note for reuse: `urllib`
needs an explicit `user-agent`; mevblocker answers `403` to the default one.

## 3. OBSERVED/M-515 — per-lane bound row at **26,754,500**; the USDC edge has held ≥255 blocks

```
RPC=https://eth.drpc.org python3 findings/harness/fee-edge-four-pool.py 26754500
```

stETH (`am=0xb8a45110…`, `treasury=0x63395eda…`):

```
   idle=2253863002827023955  mw=31422562980882542776  nav(convertToAssets)=31422562980882542776  NAV==mw
   model ceil(idle/(1-fee)) = 2274955880340597205
   X_obs (largest non-reverting withdraw) = 2274955880340597205   residual=0   [next fails: … BALANCE_EXCEEDED]
   implied fee from X_obs = 9271774321361921 (0.927177%)  vs global 9271774321361920 (0.927177%)
   crossing f* = 928272464464522769 (92.827246%)  distance f*-fee = 919000690143160849 (91.900069 pp)  => at live fee liquidity binds
```

`idle` is **bit-identical to s109..s115** (the same wei S142 measured 93 blocks earlier — 10th confirmation of M-396) and `X_obs == ceil(idle/(1−fee))`
with residual **0** is the **7th pin** of the S94/M-339 identity; `X_obs+1` still fails at the token
layer (`BALANCE_EXCEEDED`). `mw` fell to `31,422,562,980,882,542,776` — the decline is shaped in §4.

USDC (`am=0x43Ee0243…`, `treasury=0x13700035…`):

```
   idle=11269727707  mw=90595834095  nav(convertToAssets)=90595834095  NAV==mw
   X_obs (largest non-reverting withdraw) = 90595834095   residual=79220638138   [mw-payable]
```

`idle` bit-identical to s114 (`11,269,727,707`) and the mode is still **`mw-payable`** ⇒ the flip dated
at **26,754,245** (S141/M-505) has **held ≥255 blocks** (26,754,500 − 26,754,245), extending S142's
≥162-block reading by 93 blocks. No new edge was
observed, so **no new bisect** was run and the held interval is quoted from the latest edge forward
only (rule 147).

USDT: `mw-payable 17,204,657,919` (s114 `17,204,670,556`; **−12,637 over 191 blocks = −66.2/blk**,
continuous ⇒ drift, rule 139). weETH: `0/0/0`, consistent with S113/M-404. `NAV==mw` on all four lanes.

Instrument note (not fixed this tick, recorded instead of silently used): the harness's `# TABLE`
summary row **mis-renders** — its columns run together (`USDC … 9059583409579220638138` is `X_obs`
concatenated with `residual`), so the TABLE row must not be cited; the per-lane lines above are the
evidence. Raw: `findings/snapshots/s116-20270101T0242Z/per-lane.txt`.

## 4. OBSERVED/M-513 — THE FINDING: the stETH AM accrual is **negative**; S140/M-502 has the sign inverted

**(a) Shape on seven pins, forward of the s114 pin** (`dTA/dt` identical at every interval):

```
# stETH AM vault 0xb8a45110 shape  pins [26754309 … 26754500]
26754309 ts=1798768979 ta=2008245152593931813214 … mw=31422569903970016470 idle=2253863002827023955
26754347 … | dt=456 dTA=-87116643233985 dCV=-1363094943007 dMW=-1363094943007 dTA/dt=-191045270250 dMW/blk=-35870919553
26754385 … | dt=456 dTA=-87116643233984 dCV=-1363094943007 dMW=-1363094943007 dTA/dt=-191045270250 dMW/blk=-35870919553
26754423 … | dt=456 dTA=-87116643233985 dCV=-1363094943007 dMW=-1363094943007 dTA/dt=-191045270250 dMW/blk=-35870919553
26754461 … | dt=468 dTA=-89409186476984 dCV=-1398965862560 dMW=-1398965862560 dTA/dt=-191045270250 dMW/blk=-36814891120
26754499 … | dt=468 dTA=-89409186476984 dCV=-1398965862560 dMW=-1398965862560 dTA/dt=-191045270250 dMW/blk=-36814891120
26754500 … | dt=12  dTA=-2292543243000 dCV=-35870919553   dMW=-35870919553   dTA/dt=-191045270250 dMW/blk=-35870919553
```

`totalSupply` (`181,801,715,964,240,086,783,965`) and `shares(treasury)`
(`2,844,611,436,591,447,877,984`) are **bit-identical at all seven pins**, `idle` bit-identical, so this
is a pure `totalAssets` move and `mw` follows it one-for-one (`dMW == dCV` at every pin). The
per-second constant is `−191,045,270,250` wei/s; the per-block constant is `−35,870,919,553` wei, i.e.
`12 × −2,989,243,297` — the same numbers S140 recorded, **with the opposite sign**.

**(b) The sign is decided on S140's own window, freshly re-read** (`[26,754,106, 26,754,199]`):

```
26754106 ts=1798766531 totalAssets=2008245620272753385131
26754121 ts=1798766723 totalAssets=2008245583592061497137
26754199 ts=1798767659 totalAssets=2008245404773688543169
span [26754106,26754199] dt=1128s observed dTA=-215499064841962
per-second model at -191045270250: -215499064842000  residual=38
per-second model at +191045270250:  215499064842000  residual=-430998129683962
```

The observed span is **negative** and closes to **+38 wei** under the negative model; the positive model
misses by **2× the span**. FALSIFIED: *"`dTA/dt = +191,045,270,250` wei/s, a 0.300003 %/yr yield"* as
recorded at S140/M-502 and repeated in the s114 brief. CORRECTED: the same rate, **subtracting** —
`totalAssets` declines `0.300003 %/yr` of itself.

**(c) M-502's missed-slot diagnosis STANDS** (it is sign-independent, and its own printed levels were
already declining):

```
26754120 ts=1798766699 ta=2008245588177147983136
26754121 ts=1798766723 ta=2008245583592061497137   dt=24 s   dTA=-4585086485999
26754122 ts=1798766735 ta=2008245581299518254138   dt=12 s   dTA=-2292543242999
```

`dt = 24 s` and `dTA = −4,585,086,485,999 = 2 × −2,292,543,242,999.5` exactly ⇒ a skipped slot, exactly
as M-502 concluded. The recorded anomaly line `dMW=+71,741,839,106` is likewise `−71,741,839,106` in the
data's direction (2× the per-block magnitude). Rule 144 (normalise by elapsed seconds) and rule 145
(zero touching txs is evidence *for* a time-based accrual) are unaffected.

**(d) Consequences, all measured at a pin (INFERRED where marked):**

- OBSERVED: the treasury's `maxWithdraw` on the stETH lane **shrinks** `35,870,919,553` wei/block. Pinned
  end-to-end (rule 144 — normalised by elapsed seconds, not blocks):
  `mw(26,754,307) = 31,422,569,975,711,855,575` → `mw(26,754,502) = 31,422,562,909,140,703,671`,
  a fall of `7,066,571,151,904` wei over **2,364 s** (195 blocks ⇒ 197 slots, **2 skipped slots** in the
  span) = `2,989,243,297` wei/s, residual `−2,204` wei over the span. This is the mechanical reason the
  lane's `mw − X_obs` gap **widens** by exactly the NAV fall (M-410), and it is the correct reading of the
  "per-lane `mw` drift" alarm (rule 139): the drift is **downward**.
- OBSERVED: the router's stored ipToken rate fell `1.163854255299669786 → 1.163853984548365082`
  (`−2,707,512,797,040` wei per wad) across the same two readings, and `LP = rate × supply` fell
  `7,066,571,151,901` wei — the same fall the AM leg took. INFERRED: the IPOR stETH LP book and the AM
  leg decline together (≈ `−0.31 %/yr` on the rate, against the AM leg's `−0.300003 %/yr`), which is why
  `coverage` is unchanged at `1.035283x` while both absolute legs fall (rule 141's warning about derived
  columns applies: quote the ratio *and* the legs).
- INFERRED (not proven read-only): a per-second rate that is constant to 0.1 wei/s over thousands of
  blocks and has no touching transaction is a **parameterised accrual inside the third-party
  PlasmaVault** (a fee/drag that decrements `totalAssets`), not a market loss; who set it and why is
  **UNKNOWN**. It is not an IPOR entry point and moves no IPOR term.

Raw: `findings/snapshots/s116-20270101T0242Z/steth-am-leg-shape.txt`, `sign-check-s140-window.txt`.

## 5. Not measured this tick (recorded as NOT MEASURED — never as flat, rule 102)

- **Authority probe** — not due: next due **s116** (3-tick cadence from s113). Role 902 membership is
  UNKNOWN as of s115; the role-graph crawler runs only on a membership change (rule 84).
- **Second clock** — not re-run; the wall-clock leg stands as measured on the s109 event.
- **stETH bound re-bisect** — not run, and correctly so: `X_obs` is `idle`-derived and `idle` is
  bit-identical, while the fee has **0** moves in the window (M-514). Re-bisect only on a fee move or an
  `idle` move (rules 90/137).
- **USDC mode bisect** — not run: no edge appeared this tick (the `mw-payable` edge holds; rule 147).
- **Preregs** — not re-run, not re-recorded (rule 98).

## 6. Method rules added (binding, extends the set to 152)

**148 — a signed series must be verified against its LEVELS, never carried forward as a magnitude.** The
per-block constant `2,292,543,243,000` was recorded at s113 without a sign, then written as a *positive*
accrual (a yield) at s114, and it survived into the next tick's brief as "`dTA/dt = 191,045,270,250`
wei/s constant" — while the same tick's own printed `totalAssets` levels were **falling**. A magnitude is
sign-free and therefore survives every re-quote; a level cannot be faked. Test before quoting a rate:
difference two levels over the span, then compare the observation against **both** signed predictions —
the wrong sign misses by **2× the span** (here `−430,998,129,683,962` wei vs a `+38` wei residual on the
right one), so the check costs one `eth_call` and is decisive. Corollary: a diagnosis built on a ratio
of deltas (the missed slot, `dTA = 2×` the constant) is **sign-independent** and survives a sign
correction — do not re-open it; and any "yield" claim must state the direction of `totalAssets`, because
"0.3 %/yr" reads as income when it is a drag.

**149 — a composite harness that resolves `latest` per sub-probe has no single pin; the pin it prints
belongs to the LAST sub-probe.** `standing-watch.sh` runs five probes in sequence and takes its
`WATCH 0x…` line from the fifth (`emergency.txt`), while the `[B]` drift columns come from the first
(`upgrade-watch-pin.py`) — measured this tick as **exactly 2 blocks** of head advance in *both* ticks
(`s115`: value = `mw(26,754,502)`, printed pin 26,754,504; `s114`: value = `mw(26,754,307)`, printed pin
26,754,309). The consequence is not cosmetic: differencing two ticks' absolute columns mixes pins, and
here it produced an apparent `−6,994,829,312,799` wei fall over "195 blocks" where the pinned series gives
`−7,066,571,151,904` wei over **197 slots** — a 1 % error that reads exactly like a real deviation. Rules:
quote the ratio columns (pin-insensitive) from the watch, but take any absolute term from an explicitly
pinned re-read; and when a per-second rate is the model, difference **timestamps**, never block numbers
(extends 144).

## 7. Status

- **NOT PAYABLE. S28 stands.** No IPOR invariant leg moved: `surplus` `708.639481` / `898.585890`
  byte-identical, `coverage` identical on four lanes, `pause` 24/52 of 76 with 0 DISAGREE, wiring GREEN,
  both legacy ipToken identities and `NAV==mw` unchanged.
- One recorded claim **corrected**: the stETH AM accrual's sign (§4), plus a **pin-attribution hazard**
  measured in the composite watch (§1, rule 152). One instrument **added and calibrated**:
  `fee-move-census.py` (rule 146), which reported **0** fee events in 258 blocks against a reproduced
  five-move calibration.
- Next tick (s116): (a) alarm set + `param-watch.py` + `fee-move-census.py <last_checked> <head>` (quote
  the **count**); (b) per-lane row at `blockNumber−1` against the s115 baseline — **taken from an explicit
  pin, not from the watch's absolute columns** (rule 152): stETH `idle` `2,253,863,002,827,023,955` /
  `X_obs` `2,274,955,880,340,597,205` residual 0 / `mw(26,754,500)` `31,422,562,980,882,542,776`
  **falling** `2,989,243,297` wei/s — a *step* is now a deviation from that signed per-second drift, not
  from a constant; USDC `mw-payable` `X_obs = mw = 90,595,834,095`, idle `11,269,727,707`, edge 26,754,245
  held ≥255 blocks; USDT `17,204,657,919`; weETH `0/0/0`; (c) **authority probe DUE** (role 902 membership
  / delays / setter EOA), crawler only on a membership change; (d) second clock not re-run; (e) the fee
  census replaces any "unchanged since" phrasing.
  Do not re-open: S143/M-511..M-515, S142/M-507..M-510b, S141/M-503..M-506, S140/M-498..M-502 (its **sign** is corrected
  here; its missed-slot diagnosis stands), S139/M-492..M-497, S138/M-488..M-491, S137/M-484..M-487,
  S136/M-480..M-483, S135/M-477..M-479, S134/M-473..M-476, S133/M-470..M-472, S132/M-467..M-469,
  S131/M-464..M-466, S130/M-461..M-463, S129/M-458..M-460, S128/M-453..M-457, S127/M-450..M-452,
  S126/M-448..M-449, S125/M-444..M-447, S124/M-440..M-443, S123/M-437..M-439, S122/M-432..M-436,
  S121/M-428..M-431, S120/M-424..M-427, S119/M-423, S118/M-420..M-422, S117/M-416..M-419,
  S116/M-412..M-415, S115/M-410..M-411, S114/M-405, S113/M-403..M-404, S112/M-400..M-409,
  S111/M-398..M-399, S110/M-396..M-397, S109/M-393..M-395, S108/M-391..M-392, S107/M-387..M-390,
  S106/M-383..M-386, S105/M-379..M-381, S104..S99, S98..S94, S87, S85, S83, S82, S32/M-103..M-107,
  M-303, S28.
