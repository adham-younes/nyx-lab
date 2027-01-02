# S157 — s130: the instant-withdraw bound at a THIRD pin, and the fee cut is NET-NEUTRAL

Tick: `2027-01-02T01:4xZ` · head at start **26,761,347** (`0x1985883`, three RPCs agree:
drpc / publicnode / mevblocker) · stage `post_window_readonly` · read-only (`eth_call`,
`eth_call`-simulated setters, `eth_getLogs`) · **no tx** · snapshot
`findings/snapshots/s130-20270102T0142Z/`

Unit of work: the queued s129 item (b) — `fee-edge-four-pool.py` was to be re-run **only when
the fee moved or stETH `idle` moved**. It moved. So this tick is the third pin of the
S156/M-571 law, plus the closed-form *step* test that the two-pin version could not fully
discriminate (rule 190).

---

## 1. OBSERVED — the alarm set (green)

```
$ bash findings/harness/standing-watch.sh s130
WATCH 0x1985885 | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0 emerg_not_owner=0
stETH supply=26.099860015917816652 float=0.025635320984763933 AM=31.437974998301640553 LP=30.391840059910490292 coverage=1.035265x rate=1.164444561824280868
weETH supply=0.438684912160995870 float=0.486320372188819783 AM=0.000000000000000000 LP=0.486320372188819783 coverage=1.000000x rate=1.108586957762390199
USDC  supply=70196.480104 float=2750.208094 AM=90603.952813 LP=92645.521426 surplus=708.639481 coverage=1.007649x
USDT  supply=12839.637171 float=751.222950 AM=17205.354089 LP=17057.991149 surplus=898.585890 coverage=1.052678x
# SUMMARY 24 paused / 52 not-paused of 76 state-changing selectors; 7 not present in impl compare set
WIRING GREEN - every pointer matches the S2/S20 baseline
```

* five sub-probes `rc=0`; pause **24/52 of 76**, 0 `DISAGREE`; `WIRING GREEN`.
* both legacy `surplus` invariants **byte-identical to s65..s129** (`708.639481` / `898.585890`).
* `float 0.025635320984763933` **bit-identical to s129** ⇒ still no `TokenRebased` since
  26,757,377 (S154/M-565).
* OBSERVED drift, not an event: stETH `AM` and `LP` both fall `31.437978694800825395 →
  31.437974998301640553` = **−3,696,499,184,842 wei** with `float` and `supply` unchanged ⇒
  out-of-scope PlasmaVault NAV movement, **0 wei unattributed** (rule 139 shape, M-571's
  shape one tick earlier: −3,409,392,452,039).

```
$ RPC=https://eth.drpc.org python3 findings/harness/param-watch.py
PARAMDRIFT withdrawManager.getWithdrawFee: 9271774321361920 -> 7368655560654280
PARAM 0x1985885 | keys=75 drift=1 new=0
```

**`drift=1` is not a move count** (rule 180): the stored baseline is the s115-era value, so
one `drift=1` line can hide several moves. The count comes from the event series:

```
$ python3 findings/harness/fee-event-series.py
# RAW_LOGS 2 events over [26761250, 26761350]
  RAW 26761322 topic0=0x07695b29... tx=0xb72bf225... words=1
  RAW 26761323 topic0=0x9a1f74ae... tx=0x90df889b... words=1
  26761322 REQ_FEE ... from=0x6d3be3f86fb1139d0c9668bd552f05fcb643e6e6 nonce=27439 value_after=7368655560654280 = 0.736866 %
  26761323 WD_FEE  ... from=0x6d3be3f86fb1139d0c9668bd552f05fcb643e6e6 nonce=27440 value_after=7368655560654280 = 0.736866 %
FEE-SERIES 26761350 | withdraw_fee_moves=1 | request_fee_moves=1 | last_withdraw_move=26761323 | window=[26761250, 26761350] | events=2
```

* **1 + 1 move** in this window, `nonce` gap exactly **1**, **identical values**, both from
  `0x6d3b…e6e6` ⇒ the M-508 shape (two independent setters driven in lockstep by the
  operator's script), re-confirmed at a third pair.
* the move is **after** s129's window end (26,761,249) ⇒ genuinely new, not a re-read.
* fee **0.759647 %** held **893 blocks** (26,760,429 → 26,761,322); new value
  **7,368,655,560,654,280 = 0.736866 %** set at 26,761,323.
* last three **dated** move values are monotone decreasing — `0.781879 %` (26,760,131) →
  `0.759647 %` (26,760,429) → `0.736866 %` (26,761,323), −0.045013 pp over 1,192 blocks —
  and the level read at pin A (`0.830090 %` at 26,759,000) is higher still. OBSERVED trend
  over ≥2,323 blocks; **no mechanism is claimed** (only `0x6d3b…e6e6` can move it, M-510).

---

## 2. OBSERVED — the bound at a THIRD pin (`idle` still frozen)

```
$ RPC=https://eth.drpc.org python3 findings/harness/fee-edge-four-pool.py 26761349
# fee-edge-four-pool rpc=https://eth.drpc.org block=26761349 fee(global)=7368655560654280 (0.736866%)
== stETH am=0xb8a451107a9f87fde481d4d686247d6e43ed715e treasury=0x63395EDAF74a80aa1155dB7Cd9BBA976a88DeE4E
   idle=2253447329580800809  mw=31437974926524957353  nav(convertToAssets)=31437974926524957353  NAV==mw
   model ceil(idle/(1-fee)) = 2270175470686536101
   X_obs (largest non-reverting withdraw) = 2270175470686536101   residual=0   [next fails: BALANCE_EXCEEDED]
   implied fee from X_obs = 7368655560654281 (0.736866%)  vs global 7368655560654280 (0.736866%)
   crossing f* = 928320849709708421 (92.832085%)  distance f*-fee = 92.095219 pp  => at live fee liquidity binds
== USDC ... idle=11270005544 mw=90603952123 X_obs=90603952123 residual=79250285318 [mw-payable]
== USDT ... idle=11116675375 mw=17205353958 X_obs=17205353958 residual=6006155547  [mw-payable]
== weETH ... 0 / 0 / 0
```

| pin | block | fee (wad) | fee % | stETH `idle` | `X_obs` | model | residual |
|---|---|---|---|---|---|---|---|
| A | 26,759,000 | 8,300,902,705,552,310 | 0.830090 | 2,253,447,329,580,800,809 | 2,272,309,550,072,852,906 | same | **0** |
| B | 26,761,244 | 7,596,474,129,096,220 | 0.759647 | 2,253,447,329,580,800,809 | 2,270,696,617,692,125,330 | same | **0** |
| C | 26,761,349 | 7,368,655,560,654,280 | 0.736866 | 2,253,447,329,580,800,809 | 2,270,175,470,686,536,101 | same | **0** |

* `idle` **byte-identical at all three pins** (third consecutive pin, M-396's frozen AM
  balance) ⇒ a **single-variable experiment in the fee** (rule 188).
* implied fee from `X_obs` = global fee **+1 wei** at all three pins — the `ceil` inverse,
  so **no per-lane fee override** (third confirmation).
* `NAV == mw` on all four lanes; `mw/X = 13.85` ⇒ the share cap never binds; `f*` 92.83 % is
  92.10 pp above the live fee.

### The step test, both intervals (`findings/snapshots/s130-20270102T0142Z/delta-closed-form.txt`)

```
dX = idle*dfee*1e18 / ((1e18-fA)(1e18-fB))
  A->B (2244 blocks): dX_obs -1612932380727576  dX_pred -1612932380727576.750000  ratio 0.9999999999999996  dfee -704428576456090
  B->C ( 105 blocks): dX_obs  -521147005589229  dX_pred  -521147005589228.500000  ratio 1.0000000000000009  dfee -227818568441940
```

OBSERVED: both steps are reproduced by the closed form to **1.0** (the sub-wei part is the
`ceil`). INFERRED: `X` is a function of `(idle, fee_at_pin)` only — the fee is read **at the
pin**, never at the head, and there is no per-lane parameter.

### Rule 190: a three-pin law must be tested on the DERIVATIVE

A level check (residual 0) is satisfied by any monotone map through three points. With `idle`
frozen the **secant** `dX/dfee` must equal the analytic `idle*1e18/(1e18-f)^2`:

```
  A->B: secant 2.289703221  analytic@mid 2.289702933  rel +1.261e-07
  B->C: secant 2.287552806  analytic@mid 2.287552776  rel +1.317e-08
```

OBSERVED: agreement to **1.3e-7 / 1.3e-8** relative, i.e. the functional form is
`idle/(1-f)`, not merely "some increasing function of `f`".

---

## 3. OBSERVED — the fee cut is NET-NEUTRAL (the part that matters)

The gross cap moves with the fee; the **net** the treasury can obtain does not:

```
floor(X_obs*(1e18-fee)/1e18) == idle ?
  pin A: net 2253447329580800809  idle 2253447329580800809  net-idle 0
  pin B: net 2253447329580800809  idle 2253447329580800809  net-idle 0
  pin C: net 2253447329580800809  idle 2253447329580800809  net-idle 0
```

OBSERVED: at all three pins the net instant-withdrawable equals the AM's `idle` **to the
wei**. INFERRED: `X = ceil(idle/(1-fee))` is a pure **gross-up** — the fee is taken out of
the payout, so a fee cut **lowers** the headline `X` and leaves the obtainable net
**invariant**. The counter-intuitive sign recorded at s129/M-571 is now confirmed at a third
fee, and the corollary is stronger: **no fee setting in `[0, 1e18)` can relieve (or deepen)
the instant-withdraw wall in net terms** — only `idle` moves it. HYPOTHESIS (not measured,
and out of scope): the operator's monotone fee cuts are a request/withdraw-fee policy, not
wall management; nothing on-chain here supports attributing a motive.

---

## 4. OBSERVED — authority probe (due s130, 3-tick cadence from s127)

```
$ RPC=https://eth.drpc.org python3 findings/harness/withdraw-manager-param-authz.py
# withdraw-manager-param-authz manager=0xad88f84c152f9a65f71472235f9e8f3f63abee79 block=26761352
A. authority() = 0xa3281cd6a4b7e4d324ba06be334861e867fa7238
   getWithdrawFee = 7368655560654280   getRequestFee = 7368655560654280   getWithdrawWindow = 259200
B. canCall: updateWithdrawFee / updateRequestFee / releaseFunds  operator=True, random/zero/dead=False
            updateWithdrawWindow / updatePlasmaVaultAddress / setAuthority / requestShares / proxyInitialize  False for all four
C. simulated setters: operator ALLOWED on both fee setters (POSITIVE CONTROL fires);
   requestShares ALLOWED from operator, random, dead; revert data 0x068ca9d8 + caller word
```

* **membership unchanged** vs s115/M-510 (same authority, same three allowed selectors,
  `requestShares` still the only permissionless entry, same self-identifying
  `AccessManagedUnauthorized(address)`) ⇒ per rule 84 **no crawler**.
* `getWithdrawFee() == getRequestFee()` at the pin ⇒ M-508's lockstep property holds at the
  new value.

---

## 5. What this tick did NOT measure (recorded, never as flat)

* second clock — not re-run s115..s130 (wall-clock leg stands).
* the 11 inner `MorphoFlashLoanFuse` actions at 26,757,397 (vault-internal, out of scope).
* B-reachability at historical blocks (two pins, both no — S152).
* USDC/USDT mode edge: **no new edge**, so **no new bisect** (rule 147). USDC stays
  `mw-payable`, its interval now runs from the dated edge **26,754,245** to **≥26,761,349**
  (**≥7,104 blocks**, across a 0.093224 pp fee change) ⇒ the mode is the out-of-scope vault's
  instant liquidity, not a fee artefact. USDC `idle` stepped **+11 wei**
  (11,270,005,533 → 11,270,005,544) between pin B and pin C; USDT `idle` bit-identical.

## 6. Verdict

**NOT PAYABLE; S28 stands.** Every number above is a read of the in-scope lanes' own state
(`idle`, `mw`, `X_obs`, fee) plus the out-of-scope AM vaults' own `idle`/`mw`/NAV. The bound
is a **law in `(idle, fee_at_pin)` at three fees**, the fee cut is **net-neutral**, and the
only key that can move the fee is the operator EOA. Nothing open.

Do NOT re-open: S157/M-573..M-575, S156/M-571..M-572, S155/M-568..M-570, S154/M-563..M-566,
S153/M-559..M-562, S152/M-555..M-558, S151/M-548..M-554, S150/M-544..M-547,
S149/M-537..M-543, S148/M-533..M-536, S147/M-528..M-532, S146/M-524..M-527,
S145/M-520..M-523, S144/M-516..M-519, S143/M-511..M-515, S142/M-507..M-510b,
S141/M-503..M-506, S140/M-498..M-502, S139/M-497, S138/M-491, S137/M-484, S136/M-480,
S132..S135, S131/M-464..M-466, S130/M-461..M-463, S129/M-458..M-460, S128/M-453..M-457,
S127/M-450..M-452, S126/M-448..M-449, S125/M-444..M-447, S124/M-440..M-443,
S123/M-437..M-439, S122/M-432..M-436, S121/M-428..M-431, S120/M-424..M-427, S119/M-423,
S118/M-420..M-422, S117/M-416..M-419, S116/M-412..M-415, S115/M-410..M-411, S114/M-405,
S113/M-403..M-404, S112/M-400..M-409, S111/M-398..M-399, S110/M-396..M-397,
S109/M-393..M-395, S108/M-391..M-392, S107/M-387..M-390, S106/M-383..M-386,
S105/M-379..M-381, S104..S94, S87, S85, S83, S82, S32/M-103..M-107, M-303, S28.

Raw: `findings/snapshots/s130-20270102T0142Z/` (`param.txt`, `fee-series.txt`,
`per-lane-bound-26761349.txt`, `authority.txt`, `delta-closed-form.txt`) and
`findings/snapshots/watch-s130-20270102T0142Z/` (five sub-probe outputs + `SUMMARY.txt`).
