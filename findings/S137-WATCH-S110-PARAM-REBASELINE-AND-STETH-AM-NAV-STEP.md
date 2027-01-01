# S137 — s110: the two s109 UNMEASURED items are measured, and the stETH AM NAV takes a dated operator step

tick s110 · 2027-01-01T00:41:40Z · head at start **26,753,904** (`0x1983b70`) · mode `post_window_readonly`
· read-only (`eth_call` / `eth_getCode` / `eth_getBlockByNumber` / `eth_getTransactionReceipt` only, **no tx sent**)

Verdict: **NOT PAYABLE; S28 stands.** Nothing in this tick moves the payability chain.

---

## 1. OBSERVED/M-484 — the two items left UNMEASURED at s109 (rule 102) are now MEASURED

### (a) standing watch `findings/harness/standing-watch.sh s110` — rc=0 on all five sub-probes

```
WATCH 0x1983b73 | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0 emerg_not_owner=0
stETH supply=26.099860015917816652 float=0.025633425915716737 AM=31.422584467563354913 LP=30.376447634103157464 coverage=1.035283x rate=1.163854810546000246
weETH supply=0.438684912160995870 float=0.486320372188819783 AM=0.000000000000000000 LP=0.486320372188819783 coverage=1.000000x rate=1.108586957762390199
USDC  supply=70196.480104 float=2750.208094 AM=90595.098065 LP=92636.666678 surplus=708.639481 coverage=1.007650x
USDT  supply=12839.637171 float=751.222950 AM=17204.697141 LP=17057.334201 surplus=898.585890 coverage=1.052680x

# SUMMARY 24 paused / 52 not-paused of 76 state-changing selectors; 7 not present in impl compare set
WIRING GREEN - every pointer matches the S2/S20 baseline
```

Raw: `findings/snapshots/watch-s110-20270101T0041Z/` (impl, wiring, pause, soap4, emergency, SUMMARY).

- OBSERVED: pin `0x1983b73` = **26,753,907**. Eight EIP-1967 implementation slots SAME, WIRING GREEN (every pointer
  matches the S2/S20 baseline), all six SOAP terms 0, pause partition **24 paused / 52 not-paused of 76** with
  **0 DISAGREE**, `emerg_not_owner=0`.
- OBSERVED: the two surplus invariants are **byte-identical** to s65..s108 — USDC `708.639481`, USDT `898.585890`.
- OBSERVED — **the `coverage` column is NOT byte-identical for the first time since s65**: stETH
  `1.035283x` (s108 `1.035286x`, rel. −2.61e-6), USDT `1.052680x` (s108 `1.052683x`, rel. −2.20e-6);
  USDC `1.007650x` and weETH `1.000000x` unchanged at 6 dp. Legs, to the wei:

  | leg | s108 @26,748,447 | s110 @26,753,907 | delta |
  |---|---|---|---|
  | stETH float | 0.025631646988380073 | 0.025633425915716737 | **+1,778,927,336,664** |
  | stETH AM (`maxWithdraw`) | 31.420260266241351107 | 31.422584467563354913 | **+2,324,201,322,003,806** |
  | stETH LP (`rate*supply`) | 30.374121653853816993 | 30.376447634103157464 | +2,325,980,249,340,471 |
  | stETH surplus `(float+AM)−LP` | 1.071770259375914187 | 1.071770259375914186 | **−1 wei** |
  | USDT surplus | 898.585890 | 898.585890 | 0 |

  INFERRED: the ratio moved because its numerator is a **third-party vault NAV** (§2), not because any in-scope
  identity moved; the wei-exact invariant (`surplus`) moved by 1 wei. The float step is the 26,750,230 rebase
  already measured wei-exact at s109 (S136/M-480).
- OPEN RESIDUAL (UNKNOWN, off the verdict path, queued): stETH `surplus` sits **9–10 wei below** the M-438
  prereg bucket sum `1,071,770,259,375,914,196` (`−10` at s110, `−9` at s108). Buckets only move on swap
  open/close, so this is most likely the third-party `maxWithdraw` rounding inside `float+AM−LP`; it is **not**
  claimed as a bucket change and is not measured this tick.

### (b) `findings/harness/param-watch.py` — re-baselined AT THE NEW FEE, in the order the brief demanded

The committed baseline was taken at block **26,746,582** with `withdrawManager.getWithdrawFee =
11,011,733,042,269,290` (the pre-s109 value), so comparing at head would have read the two dated fee moves as
drift without isolating them. Three reads:

```
# last block BEFORE the first move, vs the OLD baseline
PARAM 0x1983b76 | keys=75 drift=0 new=0                      (pin 26,748,817)

# head, vs the OLD baseline
PARAMDRIFT withdrawManager.getWithdrawFee: 11011733042269290 -> 9271774321361920
PARAM 0x1983b76 | keys=75 drift=1 new=0                      (pin 26,753,911)

# re-baseline at the new fee
PARAM 0x1983b77 | keys=75 drift=1 new=0
# baseline written to findings/harness/param-baseline.json  (updated_block 26,753,900, fee 9,271,774,321,361,920)
```

Raw: `findings/snapshots/s110-20270101T0041Z/param-{prefee,head,rebaseline}.txt`.

- OBSERVED: at 26,748,817 — the last block before the first fee move — **drift = 0 over all 75 keys**. The only
  change between the baseline and head is **exactly one key**, and it is the fee: `11,011,733,042,269,290 ->
  9,271,774,321,361,920`, which reconciles with the two dated moves measured at s109 (26,748,818 and 26,749,414).
- INFERRED: **no other economic or authority parameter moved** across the two fee moves — pool caps, AM ratio,
  auto-rebalance thresholds, redeem fee rates, LP max collateral ratios, the nine governance addresses per pool
  (×5 pools) and the withdraw-manager admin surface are all unchanged.
- OBSERVED: baseline re-taken at 26,753,900 (`--update`), 75 keys, fee `9,271,774,321,361,920`. From s111 the
  compare starts at the new fee, so any future `PARAMDRIFT` line is a real change.

---

## 2. OBSERVED/M-485 — a dated **−0.418278 stETH NAV step** in the stETH Fusion vault, from the operator `execute()`

Found by accident of the watch: `maxWithdraw` (the AM term of the in-scope `getLiquidityPoolBalance`) was
**lower** than s109, so it was dated rather than assumed (rule 94/135).

Harness: `RPC=https://eth.drpc.org python3 findings/harness/am-nav-step-shape.py <block> ...` (new this tick; reproduces the step boundary in `findings/snapshots/s110-20270101T0041Z/mw-shape-harness.txt`), full pin set in `findings/snapshots/s110-20270101T0041Z/mw-shape.txt`
(`maxWithdraw(address)`, `totalAssets()`, `totalSupply()`, `balanceOf(treasury)` on
AM vault `0xb8a451107a9f87fde481d4d686247d6e43ed715e`, treasury arg `0x63395EDAF74a80aa1155dB7Cd9BBA976a88DeE4E`):

```
     block              maxWithdraw              totalAssets              totalSupply         shares(treasury)
  26753712     31429136138747930919   2008664806657995947951 181801715964240086783965   2844611436591447877984
  26753750     31429134739490692684   2008664717230187385345 181801715964240086783965   2844611436591447877984
  26753800     31429132945571156485   2008664602579150766619 181801715964240086783965   2844611436591447877984
  26753850     31429131115773229563   2008664485635093415519 181801715964240086783965   2844611436591447877984
  26753873     31429130290570242911   2008664432895616570905 181801715964240086783965   2844611436591447877984
  26753874     31422585579561861050   2008246154435329004036 181801715964240086783965   2844611436591447877984
  26753906     31422584431692435360   2008246081073945228049 181801715964240086783965   2844611436591447877984
  26753907     31422584395821515807   2008246078781401985049 181801715964240086783965   2844611436591447877984
```

- OBSERVED: pin 26,753,712 reproduces s109's `mw = 31,429,136,138,747,930,919` **exactly** (cross-check of the
  per-lane baseline). Two regimes are visible: a **steady pre-step drift ≈ −36.2e9 wei/block**
  (−36.82e9, −35.88e9, −36.60e9 over three 38/50/50-block windows) and a **discrete step at 26,753,874**.
- OBSERVED (bisect on `totalAssets`, `findings/snapshots/s110-20270101T0041Z/` log of the run): step block
  **26,753,874**, `totalAssets 2,008,664,432,895,616,570,905 -> 2,008,246,154,435,329,004,036`
  = **−418,278,460,287,566,869 wei = −0.418278460287566869 stETH (−0.0208237 %)**.
- OBSERVED: at the step boundary `maxWithdraw 31,429,130,290,570,242,911 -> 31,422,585,579,561,861,050`
  = **−6,544,711,008,381,861 wei**, and the model `floor(d_TA × shares / totalSupply)` gives
  `−6,544,711,008,381,862` → **residual 1 wei (rounding)**. `totalSupply` and `balanceOf(treasury)` are
  **bit-identical at every pin**, so this is a NAV step, not a share event and not a treasury withdrawal.
- OBSERVED (attribution): block 26,753,874 has 222 txs and **exactly one** touches the vault —
  tx `0x85c6f0e1eeb698f18e3c1438a3a6eb24e5c8caefe7f6de8ae9c7467ce24d8926`, `from`
  `0x6d3be3f86fb1139d0c9668bd552f05fcb643e6e6` (nonce **27,262**, 0 bytes of code) `to` the vault,
  selector **`0xbaae8abf` = `execute((address,bytes)[])`**, receipt `status 0x1`, `gasUsed 2,538,946`,
  **77 logs**; block ts `1798763735` = **2027-01-01T00:35:35Z** (6 minutes before this tick's start).
  WETH legs in the receipt go through Morpho Blue `0xbbbbbbbbbb9cc5e90e3b3af64bdaf62c37eeffcb`:
  in `2,167.056725` from `0x59cd1c87501baa753d0b5b5ab5d8416a45cd71db`, out `4,334.113449` and `180.588719`.
- INFERRED: this is the **FOURTH** instance of the operator-reallocation family (M-362 @26,739,308, M-415
  @26,742,181, M-479 @26,748,387 — all USDC) and the **first on the stETH vault**; the same 0-byte ops EOA and
  the same selector, per the S112 role map (`vault.execute` role 200 = immediate for it).
- INFERRED (why it is not payable): the AM term is the **ceiling** in `getLiquidityPoolBalance`, and on this lane
  the binding term is **idle**. `idle` at the per-lane pin is unchanged to the wei, so `X_obs` and its residual
  are unchanged (§3). This is the fourth live confirmation of S110/M-396: a `maxWithdraw` move only re-prices
  which honest monotone ceiling limits an instant withdrawal; it cannot make one payable.

---

## 3. OBSERVED/M-486 — per-lane bound row at `head−1` = 26,753,906 (per-lane lines, not the `# TABLE` row)

`RPC=https://eth.drpc.org python3 findings/harness/fee-edge-four-pool.py 26753906` — rc=0,
raw `findings/snapshots/s110-20270101T0041Z/per-lane.txt`.

| lane | idle | mw | X_obs | residual | next | f* | live fee | distance |
|---|---|---|---|---|---|---|---|---|
| stETH | 2,253,863,002,827,023,955 | 31,422,584,431,692,435,360 | 2,274,955,880,340,597,205 | **0** | `BALANCE_EXCEEDED` | 92.827251 % | 0.927177 % | 91.900074 pp |
| weETH | 0 | 0 | 0 | 0 | mw=0 | — | 0.927177 % | — |
| USDC | 11,269,419,830 | 90,595,097,720 | 11,269,424,081 | **−105,461,118** | `ERC20: transfer amount exceeds balance` | 87.560674 % | 0.927177 % | 86.633496 pp |
| USDT | 11,116,675,375 | 17,204,697,075 | 17,204,697,075 | +5,983,985,797 | `[mw-payable]` | 35.385812 % | 0.927177 % | 34.458634 pp |

- OBSERVED: `NAV == mw` on all four lanes (`convertToAssets(shares)`); `implied fee from X_obs` on stETH
  `9,271,774,321,361,921` vs global `9,271,774,321,361,920` (1 wei, the usual `ceil` residue).
- OBSERVED: fee **unchanged** at `9,271,774,321,361,920` = 0.927177 % since 26,749,414 ⇒ **no re-bisect of the
  stETH bound** (rule 90); the 20-tick flat epoch's replacement value is now itself flat for ~4.5k blocks.
- OBSERVED: stETH `X_obs − idle = 21,092,877,513,573,250` — **identical to s109** — and `X_obs` itself identical
  to s109 to the wei. The §2 NAV step did not reach the binding term.
- OBSERVED: USDC still **WALL-CLOSED**, residual `−105,461,118` **unchanged from s109** (no flip back to
  `mw-payable`) ⇒ nothing to date, rule 135 not triggered. USDT drifted `mw 17,204,709,909 -> 17,204,697,075`
  (−12,834 wei over 194 blocks; legacy AM NAV drift, same family as the s61/s62 USDT drift).

---

## 4. OBSERVED/M-487 — authority probe (DUE at s110, 3-tick cadence): NO membership drift, crawler NOT run

`python3 findings/harness/withdraw-manager-authority.py 26753910` — rc=0,
raw `findings/snapshots/s110-20270101T0041Z/authority.txt`.

- OBSERVED: manager `0xad88f84c152f9a65f71472235f9e8f3f63abee79` = **8,872 bytes**, EIP-1967 impl slot **empty**
  (non-upgradable, as in S111); `authority()` = `0xa3281cd6a4b7e4d324ba06be334861e867fa7238` (**18,539 bytes**).
- OBSERVED: `getTargetFunctionRole(manager, 0xdaf635de = updateWithdrawFee) = 902`, `grantDelay 0`,
  `adminRole 100`, `guardian 2` — identical to S112/M-401.
- OBSERVED: `canCall` / `hasRole(902, ·)` = **[1,0] for the setter EOA `0x6d3b…e6e6` ONLY**, and `[0,0]` for
  manager EOA `0xb7be…3459`, router, poolsTreasury, stETH AmmTreasury, stETH AM vault, the `0x…DeaDBeef` control
  and the zero address. `hasRole(100, ·)` = `[0,0]` everywhere ⇒ the fee key still cannot grant itself or edit
  delays. The 9-of-28 gated selector map is unchanged.
- INFERRED: the key that holds the **fee lever** (§4) is the same key that sent the **NAV step** (§2). That is the
  centralization already recorded in S111/S112 — a single 0-byte EOA with immediate `updateWithdrawFee` **and**
  `vault.execute` — not a value discrepancy (S110/M-396: both are honest monotone levers).
- Rule 84 respected: **no membership change ⇒ role-graph crawler NOT run.**

---

## 5. Not done this tick (explicitly, not silently)

- The 30-event second-clock census was **not** re-run: the only new datum it could add is folding the 30th event
  in, and the wall-clock leg was already measured on that event (s109: latency 1,308 s inside [1296,1380]). Its
  status is unchanged and is **not** claimed as re-measured here.
- No prereg was run or re-recorded (rule 98); the falsifier chain stays closed (S136/M-480).
- The stETH `surplus` −9/−10 wei residual vs the M-438 bucket sum is recorded as **UNKNOWN** and queued, not
  asserted either way.

## 6. Method (binding, extends the set to 138)

- **(138) A per-tick RATIO that has been byte-identical for 45 ticks is not an invariant — its numerator was
  just flat.** `coverage = (float + maxWithdraw)/LP` was identical to 6 dp for 45 ticks and moved this tick by
  −2.6e-6 relative, with the wei-exact `surplus` identity moving by 1 wei. Quote the **wei identity** as the
  invariant and treat the ratio as a display; when a ratio moves, re-derive it from its legs before calling it a
  change (the numerator here is a third-party vault NAV, so the ratio inherits that vault's schedule).
- **(139) A state step is dated by bisecting the STATE VARIABLE, then attributed by scanning the dated block for
  the owning address** — two instruments, 7 `eth_call`s and one `eth_getBlockByNumber`. `maxWithdraw` fell
  0.0208 % and looked like ordinary NAV drift; the bisect put it in one block and the block scan named one tx.
  Corollary: `0xbaae8abf` (`execute((address,bytes)[])` from the 0-byte ops EOA) is now the **signature of the
  reallocation family** — four instances, and it has now appeared on a second lane, so every lane's `maxWithdraw`
  is expected to step on operator activity, not only USDC's.

## 7. State

- pin 26,753,907 (watch) / 26,753,906 (per-lane) / 26,753,910 (authority) / 26,753,900 (param baseline)
- fee `9,271,774,321,361,920` (0.927177 %), unchanged since 26,749,414 ⇒ no re-bisect
- PARAM `keys=75 drift=0 new=0` **against the new baseline**; drift=1 vs the old baseline, and that 1 key is the fee
- open items: none on the verdict path; the only UNKNOWNs are the 26,750,248 depositor (S136 §7, off path) and the
  stETH surplus 9–10 wei rounding residual (this file §1a)
