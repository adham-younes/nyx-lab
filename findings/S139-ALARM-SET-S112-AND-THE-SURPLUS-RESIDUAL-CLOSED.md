# S139 — s112: alarm set green, both `mw` moves shaped as pure drift, and the last open residual (item g) CLOSED at a single pin

tick s112 · 2027-01-01T01:22Z · head at start **26,754,105** (`0x1983c39`) · mode `post_window_readonly`
· read-only (`eth_call` / `eth_getCode` / `eth_getBlockByNumber` / `eth_getLogs` single-block only,
**no tx sent**, no fork, no gate op)

Verdict: **NOT PAYABLE; S28 stands.** Nothing in this tick moves the payability chain. The prescribed
alarm set is green, both lanes whose `maxWithdraw` moved are shaped (rule 111/139) and are **drift, not
steps**, and the one residual left open since s108/s110 — the stETH `surplus` sitting "9–10 wei below the
M-438 bucket sum" — is **measured at a single pin and does not exist**: it is a cross-pin/derived-column
artefact, not a state property. Item (g) of the brief is CLOSED.

---

## 1. OBSERVED/M-492 — standing watch: all six terms 0, WIRING GREEN, coverage identical to s110 and s111

```
bash findings/harness/standing-watch.sh s112
impl    rc=0  wiring  rc=0  pause   rc=0  soap    rc=0  emerg   rc=0
WATCH 0x1983c3b | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0 emerg_not_owner=0
stETH supply=26.099860015917816652 float=0.025633425915716737 AM=31.422577257508524797 LP=30.376440424048327336 coverage=1.035283x rate=1.163854534297207121
weETH supply=0.438684912160995870 float=0.486320372188819783 AM=0.000000000000000000 LP=0.486320372188819783 coverage=1.000000x rate=1.108586957762390199
USDC  supply=70196.480104 float=2750.208094 AM=90595.360031 LP=92636.928644 surplus=708.639481 coverage=1.007650x
USDT  supply=12839.637171 float=751.222950 AM=17204.683980 LP=17057.321040 surplus=898.585890 coverage=1.052680x

# SUMMARY 24 paused / 52 not-paused of 76 state-changing selectors; 7 not present in impl compare set
WIRING GREEN - every pointer matches the S2/S20 baseline
```

Raw: `findings/snapshots/watch-s112-20270101T0122Z/` (impl, wiring, pause, soap4, emergency, SUMMARY).

- OBSERVED: pin `0x1983c3b` = **26,754,107**. Eight EIP-1967 implementation slots SAME, `WIRING GREEN`, all
  six SOAP terms 0, pause partition **24 paused / 52 not-paused of 76** with **0 DISAGREE**,
  `emerg_not_owner=0`, every sub-probe `rc=0` (pause passed first try — same as s111).
- OBSERVED: both legacy `surplus` invariants **byte-identical to s65..s111** (USDC `708.639481`,
  USDT `898.585890`), and the `coverage` column is **identical to s110 and s111 on all four lanes**
  (stETH `1.035283x`, USDC `1.007650x`, USDT `1.052680x`, weETH `1.000000x`). s110's one-off move stays a
  one-off (rule 138).
- OBSERVED — **rule 141 reproduces for the second consecutive tick**: the coverage line's `AM` term is
  `31.422577257508524797`, which is the value at **26,754,105** (§4 pin 5), while the `WATCH` line pinned
  **26,754,107**. The two-block offset is `2 × 35,870,919,553 = 71,741,839,106` wei of measured drift (§4).
  Do not read the AM column as a WATCH-pin value.

## 2. OBSERVED/M-493 — `param-watch.py`: **drift=0, new=0** over 75 keys; fee unchanged ⇒ no re-bisect

```
RPC=https://eth.drpc.org python3 findings/harness/param-watch.py
...
   withdrawManager.getWithdrawFee                           9271774321361920
PARAM 0x1983c3c | keys=75 drift=0 new=0
```

- OBSERVED: at `0x1983c3c` = 26,754,108 every one of the 75 keys equals the s110 baseline (26,753,900,
  fee `9,271,774,321,361,920`). `new=0`.
- OBSERVED: fee `9,271,774,321,361,920` = **0.927177 %**, **third identical read** (s110 baseline, s111,
  s112) over ~4,694 blocks ⇒ **no re-bisect due** (rule 90). The two dated moves at 26,748,818 / 26,749,414
  (S136/M-483) remain the complete fee history of the epoch.

## 3. OBSERVED/M-494 — per-lane bound row at 26,754,104: stETH residual 0 (6th confirmation), USDC still WALL-CLOSED

```
RPC=https://eth.drpc.org python3 findings/harness/fee-edge-four-pool.py 26754104
```

| lane | idle | mw | X_obs | residual | next | f\* | live |
|---|---|---|---|---|---|---|---|
| stETH | 2,253,863,002,827,023,955 | 31,422,577,293,379,444,350 | 2,274,955,880,340,597,205 | **0** | `BALANCE_EXCEEDED` | 92.827250 % | 0.927177 % |
| weETH | 0 | 0 | 0 | 0 | mw=0 | – | 0.927177 % |
| USDC | 11,269,419,830 | 90,595,360,376 | 11,269,424,081 | **−105,461,118** | `ERC20: transfer amount exceeds balance` | 87.560710 % | 0.927177 % |
| USDT | 11,116,675,375 | 17,204,684,045 | 17,204,684,045 | mw-payable | – | 35.385763 % | 0.927177 % |

- OBSERVED: stETH `idle` `2,253,863,002,827,023,955` and `X_obs` `2,274,955,880,340,597,205` are
  **bit-identical to s109, s110 and s111**; residual **0**; next `BALANCE_EXCEEDED`;
  `X_obs − idle = 21,092,877,513,573,250` identical ⇒ **6th live confirmation of S110/M-396** (the AM term
  is the ceiling and `idle` binds, so the third-party vault's NAV schedule cannot move the extractable amount).
- OBSERVED: USDC **still WALL-CLOSED**, `X_obs 11,269,424,081` and residual **−105,461,118** both
  **bit-identical to s109..s111** ⇒ no flip back ⇒ rule 135 not triggered, nothing to date.
- OBSERVED: USDT `X_obs == mw = 17,204,684,045` (s111 `17,204,690,200`; −6,155 wei / 94 blocks); weETH
  `0/0/0`; `NAV == mw` on all four lanes; `f* 92.827250 %` vs live `0.927177 %` = **91.900073 pp below**.
- OBSERVED: implied fee from `X_obs` on stETH = `9,271,774,321,361,921` = global fee **+1 wei** (the
  known 1-wei ceiling artefact, S114), unchanged in shape.

## 4. OBSERVED/M-495 — the stETH `mw` fall is **pure drift**, and the whole series is the vault's own share math

`maxWithdraw` came in below s111, so it was shaped before being named (rules 111/139):

```
RPC=https://eth.drpc.org python3 findings/harness/am-nav-step-shape.py 26754099 26754100 26754101 26754102 26754103 26754104
     block              maxWithdraw              totalAssets              totalSupply         shares(treasury)
  26754099     31422577472734042114   2008245636320556086128 181801715964240086783965   2844611436591447877984
  26754100     31422577436863122561   2008245634028012843128 181801715964240086783965   2844611436591447877984
  26754101     31422577400992203008   2008245631735469600129 181801715964240086783965   2844611436591447877984
  26754102     31422577365121283455   2008245629442926357129 181801715964240086783965   2844611436591447877984
  26754103     31422577329250363903   2008245627150383114129 181801715964240086783965   2844611436591447877984
  26754104     31422577293379444350   2008245624857839871130 181801715964240086783965   2844611436591447877984
```

- OBSERVED: `d_totalAssets` = `−2,292,543,243,000 / −2,292,543,242,999` per block (constant), `d_maxWithdraw`
  = `−35,870,919,553` with **one** `−35,870,919,552` in five steps, and `totalSupply` **and**
  `shares(treasury)` **bit-identical at every pin** ⇒ **drift, not a step**; the rate is the same one measured
  at s111 (`−35,870,919,553/blk`), i.e. no regime change.
- OBSERVED — **the model is exact**: `floor(totalAssets × shares(treasury) / totalSupply)` reproduces the
  observed `maxWithdraw` at **all six pins with residual 0**. So the entire series is the third-party vault's
  own share arithmetic over a linearly drifting NAV; there is no operator schedule to date here.
- OBSERVED: cross-pin against s111 (`26,754,010`, `mw 31,422,580,665,245,882,314`) the fall over **94** blocks
  is `3,371,866,437,964` wei versus `94 × 35,870,919,553 = 3,371,866,437,982` ⇒ residual **−18 wei**, which
  is the accumulated floor of a rate that alternates between `…553` and `…552` (the per-block step list above),
  not a second event.

## 5. OBSERVED/M-496 — the USDT `mw` fall is also pure drift (rule 139 satisfied for both moving lanes)

```
RPC=https://eth.drpc.org AM_VAULT=0xAbAb980f0eCB232D52f422C6B68D25C3d0c18E3e TREASURY=0x28BC58e600eF718B9E97d294098abecb8c96b687 \
  python3 findings/harness/am-nav-step-shape.py 26754099 26754100 26754101 26754102 26754103 26754104
  26754099              17204684372              73521138616            6613615010127            1547652293674
  26754100              17204684307              73521138337            6613615010127            1547652293674
  26754101              17204684241              73521138057            6613615010127            1547652293674
  26754102              17204684176              73521137777            6613615010127            1547652293674
  26754103              17204684110              73521137497            6613615010127            1547652293674
  26754104              17204684045              73521137217            6613615010127            1547652293674
```

- OBSERVED: `d_totalAssets` = `−279 / −280` per block (constant), `d_maxWithdraw` alternates
  `−65 / −66`, `totalSupply` and `shares(treasury)` **bit-identical at every pin** ⇒ drift, no step. The
  s111→s112 fall is `−6,155` over 94 blocks = **−65.48/blk**, continuous with s110→s111 (`−6,875` / 104 =
  −66.11/blk).
- OBSERVED: the same share-math model reproduces USDT `maxWithdraw` with residual **0 at 5 of 6 pins and
  −1 at 26,754,101** — model slack of one unit (USDT's vault converts through an extra rate), **not**
  evidence of an event; the "no step" verdict rests on the constant `d_totalAssets` plus bit-identical
  supply/shares, not on the model alone.

## 6. OBSERVED/M-497 — item (g) CLOSED: at ONE pin the stETH surplus **is** the bucket sum, exactly

The brief carried one open residual (s108 `−9` wei, s110 `−10` wei) described as "the stETH `surplus` sits
9–10 wei below the M-438 prereg bucket sum `1,071,770,259,375,914,196`". All five buckets and the three
surplus terms were read **at the same pin**, four times:

```
RPC=https://eth.drpc.org python3 -   # imports findings/harness/freeze-margin-rebase-step.py :: state(pin)
pin 26754102: float=25633425915716737 mw=31422577365121283455 lp=30376440531661085996 buckets=1071770259375914196 surplus=1071770259375914196 surplus-buckets=+0 ident_resid=0
pin 26754103: float=25633425915716737 mw=31422577329250363903 lp=30376440495790166444 buckets=1071770259375914196 surplus=1071770259375914196 surplus-buckets=+0 ident_resid=0
pin 26754104: float=25633425915716737 mw=31422577293379444350 lp=30376440459919246891 buckets=1071770259375914196 surplus=1071770259375914196 surplus-buckets=+0 ident_resid=0
pin 26754105: float=25633425915716737 mw=31422577257508524797 lp=30376440424048327338 buckets=1071770259375914196 surplus=1071770259375914196 surplus-buckets=+0 ident_resid=0
```

- OBSERVED: `surplus = float + mw − LP` equals the M-438 bucket sum `1,071,770,259,375,914,196`
  **exactly, residual 0, at four consecutive pins**, and the full identity
  `float + mw − buckets − LP` is **0** at each. Bucket legs at 26,754,104: `collatPF 0`, `collatRF 0`,
  `pubFee 360,000,000,000,000,000`, `treasuryBucket 711,770,259,375,914,196`, `liqDeposits 0`.
- OBSERVED: the **derived** LP column (`floor(rate × supply / 1e18)`) at 26,754,104 is
  `30,376,440,459,919,246,885` versus the true `getLiquidityPoolBalance()` `30,376,440,459,919,246,891`
  ⇒ **−6 wei**, so a surplus computed from the derived column reads **buckets + 6** — i.e. the truncation
  pushes the apparent surplus **above** the bucket sum, not below it. Round-trip check:
  `floor(LP_true × 1e18 / supply) == rate` is **True**.
- INFERRED (labelled): the historical `−9/−10` wei is therefore **not a state property** — at a consistent
  pin the gap is 0 — and it is **not** reproduced by the derived-LP truncation either (which gives `+6`
  here, opposite sign). It is a **cross-pin/derived-column artefact** of the S137 §1a table, whose `AM`
  term and `LP` term were read at pins two blocks apart (rule 141, re-confirmed in §1). The specific
  arithmetic path of the `−10` is **not claimed**; the item is retired as a measurement artefact, not as a
  bucket change. **Item (g) CLOSED.** No bucket moved: `pubFee` and `treasuryBucket` are the M-438 values.

## 7. Not measured this tick (recorded as NOT MEASURED — never as flat, rule 102)

- **Authority probe**: not due (last run s110; cadence 3 ticks ⇒ **due s113**). Role 902 membership is
  UNKNOWN as of s112. Role-graph crawler not run (rule 84: only on a membership change).
- **Second clock / Lido census**: not re-run. The wall-clock leg stands as measured on the s109 event
  (latency 1,308 s inside `[1296,1380]`; the block projection overshot by 23 blocks).
- **Fee re-bisect**: not due — the fee did not move (rule 90).
- **Preregs**: not re-run, not re-recorded (rule 98). Falsifier chain (S136) untouched.
- No transaction was sent, no fork was started, no gate operation was attempted.

## 8. Method rules added (binding, extends the set to 143)

**(142) A residual computed from DERIVED columns has a sign, and the sign is part of the claim.**
`LP_display = floor(rate × supply / 1e18) ≤ LP_true`, so any surplus built from it reads **too high**, and a
recorded *deficit* cannot be explained by that floor. Before a residual is called "rounding", re-read **every**
term at **one** pin: here that turned a 2-tick-old "−10 wei below the bucket sum" into **exactly 0** and closed
the item. Corollary: a residual that changes sign between ticks (`−9` at s108, `−10` at s110) is a strong hint
that it is an artefact of *how* it was computed, not of the state.

**(143) `floor(totalAssets × shares / totalSupply)` is the drift-vs-step discriminator for a third-party
vault's `maxWithdraw`.** If the model reproduces the observed value with residual 0 across ≥6 pins, then a
"constant rate of change" is the vault's **own share arithmetic** over a drifting NAV and there is no operator
schedule to date (stETH, 6/6 exact). If it reproduces to 0/±1, the slack is model resolution, **not** an event
(USDT, 5/6 exact, one `−1`), and the verdict must lean on bit-identical `totalSupply`/`shares` plus a constant
`d_totalAssets` instead. The accumulated residual of an alternating per-block step is the floor sum, not a
second event: stETH's `−18` wei over 94 blocks is exactly that.

## 9. Status

**NOT PAYABLE; S28 stands.** Freeze class stays CLOSED (S32 + S113 + S123..S126). No open hypothesis, no
open UNKNOWN, no open structural class: item (g) was the last queued item and it is now closed by
measurement (§6). A new class must be NAMED before it is measured, must SPAN functions, and must enumerate
every route out of the property (rule 126).
