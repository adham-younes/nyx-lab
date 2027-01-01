# S146 — the "third-party mint" is the protocol's own 10 % performance-fee mint, and it DILUTES

Tick s119, 2027-01-01T03:41Z start / 03:5xZ end, sandbox clock. Head at start **26,754,801** (`0x1983eed`),
head at the per-lane work pin **26,754,840**; every measurement below is read-only (`eth_call`,
`eth_getLogs`, `eth_getBlockByNumber`, `eth_getTransactionReceipt`). **No transaction was sent.** Stage is
`post_window_readonly` (grant `G-5c3e21e6a836` expired 2026-12-25T04:45Z; `findings/RENEWAL-REQUEST.md`).

Labels: **OBSERVED** = raw output reproduced by the printed command; **INFERRED** = derived from observed
numbers with the derivation shown; **HYPOTHESIS** = not established; **UNKNOWN** = not measured.

**Result in one line.** S145 §2's open UNKNOWN is **closed**: the "third-party share mint" into the USDC AM
vault is the **protocol's own 10.000 % performance-fee share mint to its treasury `0xb7be…3459`**, triggered
by the **operator EOA `0x6d3b…e6e6`** — and it **lowers** existing holders' rate. The rate *rise* is the
**market revaluation** booked in the same transaction. Both legs are now separated by an identity that
closes to **residual 0**. A second correction follows from it: the USDC leg's "negative accrual"
(S145/M-521) is the **management fee accruing**, wei-exactly, not a loss.

---

## 0. Alarm set (run first, rule 107) — green

`bash findings/harness/standing-watch.sh s119` → `findings/snapshots/watch-s119-20270101T0341Z/`:

```
WATCH 0x1983eef | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0 emerg_not_owner=0
stETH supply=26.099860015917816652 float=0.025633425915716737 AM=31.422552255477596484 LP=30.376415422017399014 coverage=1.035283x rate=1.163853576359849868
weETH supply=0.438684912160995870 float=0.486320372188819783 AM=0.000000000000000000 LP=0.486320372188819783 coverage=1.000000x rate=1.108586957762390199
USDC  supply=70196.480104 float=2750.208094 AM=90596.077269 LP=92637.645882 surplus=708.639481 coverage=1.007650x
USDT  supply=12839.637171 float=751.222950 AM=17204.638341 LP=17057.275401 surplus=898.585890 coverage=1.052681x
# SUMMARY 24 paused / 52 not-paused of 76 state-changing selectors; 7 not present in impl compare set
WIRING GREEN - every pointer matches the S2/S20 baseline
```

- **OBSERVED** — all five sub-probes `rc=0`; printed pin `0x1983eef` = **26,754,807**; six SOAP terms `0`,
  `impl_drift=0`, `wiring_drift=0`; pause **24/52 of 76** with **0 DISAGREE**; `emerg_not_owner=0`; both
  legacy `surplus` invariants byte-identical to s65..s118 (`708.639481` / `898.585890`); `float`
  bit-identical to s114..s118 (`0.025633425915716737` — no stETH rebase since 26,750,230); `WIRING GREEN`.
- **OBSERVED** — `RPC=https://eth.drpc.org python3 findings/harness/param-watch.py` → `PARAM 0x1983ef5 |
  keys=75 drift=0 new=0`, fee `9,271,774,321,361,920` (**10th** identical head read).
- **OBSERVED** — `python3 findings/harness/fee-event-series.py` →
  `FEE-SERIES 26754806 | withdraw_fee_moves=0 | request_fee_moves=0 | last_withdraw_move=NONE | window=[26754700, 26754806] | events=0`.
  **0** fee-update events over **107 blocks**, so the withdraw fee has held **≥ 1,991 blocks** since
  26,752,987 (quoted as a **COUNT**, rule 146).
- **OBSERVED** — `pycryptodome` was **absent again** at container start (3rd consecutive tick, s117/s118/s119)
  and installed before the alarm set (`import Crypto` → 4.8.1).

---

## 1. THE WORK ITEM — S145 §2's UNKNOWN, closed with a zero-residual identity

S145 left one question open: *why does a share mint into the USDC AM vault raise the existing holders'
rate?* with two candidates — (i) a mint priced against a stale `totalAssets`, (ii) a mint fee credited to
holders. **Neither is needed**: the mint is not a deposit, and the rise does not come from it.

New committed instrument `findings/harness/usdc-am-fee-mint-census.py` (read-only; count witness printed
before the value witness, rule 159):

`RPC=https://eth.drpc.org FEE_CFG=1 python3 findings/harness/usdc-am-fee-mint-census.py 26754400 26754900`
→ `findings/snapshots/s119-20270101T0352Z/usdc-am-fee-mint-census.txt`

```
# usdc-am-fee-mint-census vault=0x43Ee0243eA8CF02f7087d8B16C8D2007CC9c7cA2 asset=0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48 market=14 range=[26754400, 26754818]
# MINTS 8
# RANGE_STATE lo=26754400 ta=167630935199 ts=14874400774386 taim=153978936455 idle=11269727707
# RANGE_STATE hi=26754834 ta=167631628147 ts=14874409396196 taim=153979844268 idle=11269791595
# NET d_ta=692948 over 434 blocks = 1596.65/block | d_taim=907813 d_idle=63888 d_ts=8621810
```

### 1.1 The mints are protocol fee mints, not deposits — 8/8, one caller, one recipient

- **OBSERVED** — **8** mint Transfers (`Transfer(0x0 → *)`) on the vault in `[26,754,400, 26,754,818]`,
  **8/8 to the same address `0xb7be82790d40258fd028beef2f2007dc044f3459`** (`# RECIPIENTS 1`), **8/8 sent by
  the same EOA `0x6d3be3f86fb1139d0c9668bd552f05fcb643e6e6`** (`# CALLERS 1`) — the same operator key that
  moves the withdraw fee (S142/M-508) — at blocks **26,754,444 / 494 / 543 / 594 / 644 / 692 / 742 / 792**,
  inter-mint gaps **48…51 blocks**. `0xb7be…3459` is the protocol's `poolsTreasuryManager` (already in the
  `param-watch` key set as `weETH.gov.poolsTreasuryManager`).
- **OBSERVED** — there is **no `Deposit` event** anywhere in the window (`eth_getLogs` on the vault for
  `Deposit(address,address,uint256,uint256)` = `0xdcbc1c05…` over `[26,754,400, 26,754,900]` → `n=0`), so no
  user deposit path ran; the vault is an ERC-4626 (`deposit`/`mint`/`withdraw`/`redeem` are in the deployed
  ABI) whose share supply only grew through these fee mints in this window.
- **OBSERVED** — selector of 7/8 mints is **`0xe9a2e778` = `updateMarketsBalances(uint256[])`** (recomputed
  locally from the deployed Sourcify ABI of the vault), carrying `[14]`; the 8th (26,754,742) is
  **`0xbaae8abf`**, which is **not** in the deployed ABI — see §4 UNKNOWN.
- **INFERRED** — `0x43Ee…7cA2` ("IPOR USDC Ethereum Optimizer", `ipUSDCfusion`, 8-dec shares, asset USDC
  6-dec) and `0xb7be…3459` are **not** among the 11 in-scope addresses (`state/engage/S1-SCOPE-MAP.md`); the
  in-scope holder is `0x1370…7Dc9` (`AmmTreasuryUsdcProxy`), which holds **shares** of this vault. So this
  section explains an in-scope **valuation** path; it does not open a new in-scope surface.

### 1.2 The fee is exactly 10.000 % of the realized profit, measured from the shares themselves

Per mint, with `P` = the `MarketBalancesUpdated(uint256[],int256)` value word in the same transaction:

| block | shares minted | MBU profit `P` | `fee_value = shares·TA_pre/S_pre` | fee/P | `floor(0.10·P·S1/TA1)` − shares |
|---|---|---|---|---|---|
| 26,754,444 | 1,127,263 | 127,042 | 12,703 | 9.9991 % | **0** |
| 26,754,494 | 1,178,373 | 132,801 | 13,279 | 9.9992 % | **0** |
| 26,754,543 | 1,146,073 | 129,168 | 12,915 | 9.9986 % | **−1** |
| 26,754,594 | 1,192,924 | 134,450 | 13,443 | 9.9985 % | **−89** |
| 26,754,644 | 1,163,286 | 131,100 | 13,109 | 9.9992 % | **−1** |
| 26,754,692 | 906,582 | 102,174 | 10,216 | 9.9986 % | **0** |
| 26,754,742 | 940,034 | 42,059 | 10,593 | 25.1860 % | 566,913 (see §1.4) |
| 26,754,792 | 967,275 | 109,019 | 10,900 | 9.9983 % | **0** |

- **OBSERVED** — 7 of 8 mints price as `shares = floor(0.10 × P × S1 / TA1)` with delta `0, 0, −1, −89, −1,
  0, 0` on totals of 0.9–1.2 M shares (≤ 7.5 × 10⁻⁵ relative, inside one block's 638-wei drift), so the
  **performance fee rate is 10.000 %** — a *behavioural* measurement, independent of the
  `PerformanceFeeDataConfigured` event (which is **not** in this window: `FEE_CFG=1` scan over
  `[26,724,400, 26,754,818]` returned **0** such events).
- **INFERRED** — the fee is paid by **dilution**, not by removing assets: `totalAssets` rises by the full
  profit and the fee is taken as newly minted shares. That is why the mint **lowers** the rate (§1.3).

- **OBSERVED** — census totals: `sum_profit = 907,813` wei over the 8 mints, `sum_fee_value = 97,158` wei
  (`fee_rate_of_profit = 10.7024 %` — above 10 % **only** because the §1.4 transaction's fee base was
  `ΔtotalAssets`, not its MBU word; on the 7 plain mints the ratio is 9.998–9.999 %). Note
  `sum_profit = 907,813` is **identical** to `d_taim(14)` over the same range — the whole market-14 move is
  the eight revaluations, nothing else.

### 1.3 The rate identity: revaluation RAISES, fee mint LOWERS, and the sum is the observation

For every mint, `rate = TA/TS` at `b−1` and `b`, against the exact prediction
`(1 + ΔTA/TA₀) / (1 + m/S₀) − 1`:

```
MINT 26754644 ... shares=1163286
   PRE  ta=167631302380 ts=14874405419019 taim=153979459916 idle=11269727707
   POST ta=167631432842 ts=14874406582305 taim=153979591016 idle=11269727707 | d_ta=130462 d_ts=1163286 d_taim=131100 d_idle=0
   MBU marketIds=[14] profit_words=[131100]
   RATE r0=11269781726243660 r1=11269789615769877 observed_rel=7.000603e-07 predicted_rel=7.000603e-07 residual=2.220e-16
   LEGS revaluation=7.782675e-07 dilution=-7.820722e-08 sum=7.000603e-07
```

- **OBSERVED** — `observed_rel − predicted_rel` = **0.000e+00** or **2.22e-16** at **8/8** mints.
- **OBSERVED** — the two legs, printed per mint: **revaluation** `+7.54e-7 … +7.98e-7` (positive, from
  `ΔTA/TA₀`) and **dilution** `−6.09e-8 … −8.02e-8` (negative, from `m/S₁`). The mint contributes **≈ −10 %
  of the rise**; it never causes it.
- **OBSERVED** — `ΔtotalAssetsInMarket(14) == MBU profit` at 8/8 mints (`d_taim` 127,042 / 132,801 / 129,168 /
  134,450 / 131,100 / 102,174 / 42,059 / 109,019) and `idle` (USDC `balanceOf(vault)`) is **unchanged** at 7/8
  mints ⇒ the up-leg is a **market-14 revaluation**, not an asset transfer into the vault.
- **INFERRED (and this is the answer to S145 §2)** — the mechanism is: operator calls
  `updateMarketsBalances([14])` → market 14 is marked up by `P` → `totalAssets` rises → the vault mints
  `0.10·P` worth of shares to the protocol treasury. Existing holders' rate rises by
  `P/TA₀ − 0.10·P/(TA₀·(1+…))` ≈ `0.9 × P/TA₀`. Neither candidate (i) nor (ii) in S145 is needed: **there is
  no stale-price mint and no fee credited to holders — the mint is a fee *paid* by holders.**

### 1.4 The one transaction that is not a plain revaluation (and what it is not)

- **OBSERVED** — at **26,754,742** the selector is `0xbaae8abf` (not in the deployed ABI), the MBU word is
  `42,059`, but `d_taim(14) = 42,059` **and** `d_idle = +63,888` with `d_ta = 105,309`, and the fee shares
  (940,034) price at **25.19 %** of the MBU word but at **10.00 %** of `d_ta` (implied fee base 105,930 vs
  `d_ta` 105,309, i.e. inside one block's drift). **INFERRED** — the fee base is `ΔtotalAssets`, not the MBU
  word, and this transaction moved 63,888 wei of USDC from market 14 to `idle` (a market→idle redemption)
  which counts in `ΔTA` but not in the MBU word. This is the **same selector** s114/M-505b saw as the single
  transaction touching the USDC wall on the in-scope lane (`0xbaae8abf`, ops EOA).
- **UNKNOWN** — `0xbaae8abf` does not resolve against the deployed ABI and **no `MarketSubstratesGranted`
  event exists** in `[26,730,000, 26,754,840]` (census: **0** grants), so the dispatch route of that selector
  is not identified. It is not needed for payability (it produced a normal MBU + a normal 10 % fee mint), but
  it is recorded as an unresolved dispatch, not as "explained".

---

## 2. CORRECTION to S145/M-521 — the USDC leg's "negative accrual" IS the management fee, wei-exactly

S145 concluded "the USDC AM leg's own accrual is NEGATIVE (−53.2 wei/s)" from the two intervals where
`totalSupply` was constant — i.e. **exactly the intervals between fee mints**. That is a selection effect:
the vault has a *second*, continuously-accruing fee bucket, `getUnrealizedManagementFee()` (`0x3032403a`),
which is **subtracted** from `totalAssets`.

`getUnrealizedManagementFee()` read at `b−1` and `b` for each mint, and across the three inter-mint intervals:

```
block   profit       dTA     dFee  profit-dFee  resid
26754444   127042    126404     638       126404      0
26754494   132801    131525    1276       131525      0
26754543   129168    128530     638       128530      0
26754594   134450    133812     638       133812      0
26754644   131100    130462     638       130462      0
26754692   102174    101536     638       101536      0
26754792   109019    108380     639       108380      0
DRIFT [26754645,26754691] dTA=-30618 dFee=30618 blocks=47 dTA/blk=-651.4 dFee/blk=651.4
DRIFT [26754693,26754741] dTA=-31256 dFee=31256 blocks=49 dTA/blk=-637.9 dFee/blk=637.9
DRIFT [26754743,26754791] dTA=-31256 dFee=31256 blocks=49 dTA/blk=-637.9 dFee/blk=637.9
```

- **OBSERVED — the identity `ΔtotalAssets = MBU_profit − Δ(unrealizedManagementFee)` holds with residual 0
  at 7/7 mint blocks**, and **`ΔtotalAssets = −Δ(unrealizedManagementFee)` with residual 0 across 3/3
  inter-mint intervals** (47/49/49 blocks).
- **INFERRED — M-521's sign is superseded, not merely refined.** The inter-mint `−53.2 wei/s`
  (`−637.9 … −651.4` wei/block) is **the management fee accruing at a near-constant rate**, not decay of the
  position. The gross leg is **positive**: realized profits of 127,042 … 134,450 wei every ~50 blocks
  (≈ +2,600/block). **Net** over the measured window, `TA(26,754,400) = 167,630,935,199` →
  `TA(26,754,840) = 167,631,624,320` = **+689,121 over 440 blocks = +1,566.2/block = +130.5 wei/s**
  (**positive**, where S145 reported the lane as falling).
- **OBSERVED** — the same statement at block resolution: `TA` at 26,754,643 = `167,631,302,380`, at
  26,754,644 = `167,631,432,842` (+130,462 = profit 131,100 − fee 638), at 26,754,645 = `167,631,432,204`
  (−638). The sawtooth is real and its period is the operator's revaluation cadence.
- **INFERRED — why S145 saw "negative" twice.** Its five-pin profile happened to land on mint blocks for the
  up-legs and on inter-mint blocks for the down-legs; both readings were correct *for their interval*, and
  the two-point average of them (`+91,747`) was neither. Rule 157 said "read the sign of the underlying leg
  from the intervals where the other input is held constant" — that is exactly the wrong control when the
  held-constant input (`totalSupply`) is held constant *precisely because* no fee mint occurred. **A control
  chosen for statistical convenience can be a proxy for the treatment.**

---

## 3. What this does NOT change (payability)

- **OBSERVED** — the fee mint pays `0xb7be…3459`, a **protocol** treasury outside the 11 in-scope addresses;
  the in-scope treasury `0x1370…7Dc9` is a **passive shareholder** (its share count is constant across all
  eight mints), and its `maxWithdraw` still equals `floor(shares × TA / TS)`.
- **INFERRED** — a holder cannot accelerate the fee mint (only the operator EOA can call
  `updateMarketsBalances`), cannot affect `P` (market 14 is out of scope), and receives `0.9 × P/TA₀` of every
  revaluation pro-rata whether or not it acts. There is no extraction path here for the in-scope treasury, and
  none for a third party either: the fee shares go to the protocol, not to `msg.sender`.
- **NOT PAYABLE. S28 stands.** This tick moves the *explanation* of the USDC lane, not the payability chain.

---

## 4. UNKNOWNs recorded (not attributed, not "explained")

1. **`0xbaae8abf` dispatch** — accepted by the vault, not in its deployed ABI, no `MarketSubstratesGranted`
   event in `[26,730,000, 26,754,840]`; it produced an MBU, a 10 % fee mint and a 63,888-wei market→idle
   redemption (§1.4). **UNKNOWN.**
2. **The vault's third position** — `totalAssets 167,631,624,320 − idle 11,269,791,595 −
   totalAssetsInMarket(14) 153,979,844,268 = 2,381,988,457` wei at 26,754,840. `totalAssetsInMarket(m)` is
   zero/reverting for every `m` in `0…20` except 14, and `getUnrealizedManagementFee()` = `931,929` does not
   explain it. So **2,381.99 USDC of the vault's assets sit in a position this ABI does not name**; it drifted
   `−642/block` in the same window as the others. **UNKNOWN**, recorded with its exact value so it is not
   re-derived.
3. **Management-fee rate** — not measured (the `ManagementFeeDataConfigured` event is not in the window).
   Only its *effect* (`−637.9 … −651.4` wei/block, ≈ 24 % of gross at the current profit cadence) is measured.

---

## 5. METHOD (binding, extends the set to 163)

- **(161) A mint that raises the rate is not a mystery to be explained — first ask whether the *mint* is
  what moved the rate.** Decompose the block as `(1 + ΔTA/TA₀)/(1 + m/S₀) − 1` before narrating a mechanism:
  here the revaluation leg was `+7.5e-7` and the mint leg `−7.6e-8`, so the mint was a **fee**, and the
  "third-party depositor" never existed. Two candidate mechanisms (stale price, holder fee) were both
  plausible prose and both wrong; the identity cost one multiplication.
- **(162) `totalAssets` of a fee-bearing vault is a NET number: a "negative accrual" measured between
  realizations can be the fee bucket.** Always read the fee getters (`getUnrealizedManagementFee`) alongside
  `totalAssets` and difference them; `ΔTA = profit − Δfee` held with residual **0** at 7/7 blocks and
  `ΔTA = −Δfee` with residual **0** across 3/3 intervals. Without that leg, a fee looks like a loss and a
  profitable vault looks like a decaying one.
- **(163) A control that is held constant *because* the treatment did not occur is not a control.**
  S145 restricted its sign reading to `totalSupply`-constant intervals; those are exactly the intervals
  between fee mints, so the "underlying accrual" it measured was the fee bucket. Before using an
  `X constant` subsample, name the *reason* `X` is constant, and check it is not the treatment's own
  indicator.

---

## 6. State / next

- Raw: `findings/snapshots/s119-20270101T0352Z/` (census + watch log) and
  `findings/snapshots/watch-s119-20270101T0341Z/` (five sub-probes).
- New committed instrument: `findings/harness/usdc-am-fee-mint-census.py`
  (`RPC=… python3 … [lo] [hi]`, `FEE_CFG=1` to also scan fee-config events; `MARKET=` selects the market).
- Not measured this tick (recorded, never as "flat"): authority probe (due **s120**), second clock, stETH
  re-bisect (no fee move, `idle` bit-identical ⇒ rule 90), USDC wall bisect (no new edge), preregs (rule 98),
  fee history below 26,400,000.
- Next (s120): (a) alarm set + `steth-mw-drift-slots.py` (wall clock) + per-lane row; (b) **authority probe
  (due)** — 3-tick cadence from s117; (c) resolve `0xbaae8abf` by scanning `MarketSubstratesGranted` over a
  wider historical range (background, bounded) and by dispatch-census on the vault; (d) the vault's third
  position (§4.2) — enumerate market ids from `MarketBalancesUpdated` history instead of `0…20`; (e) the fee
  history span below 26,400,000 remains the only UNMEASURED fee window.
