# S159 — the AM mark does not "drift": it accrues, per BLOCK-TIME, at 0.3000021 %/yr; the s131 "+1.0 %" residual is a unit error, closed to 43 wei

tick s132 · 2027-01-02T02:2xZ (sandbox clock) · post-window **READ-ONLY** · spans
`[26,761,454, 26,761,543]` (89 steps) and `[26,761,349, 26,761,454]` (105 steps) ·
`eth_call` + `eth_getBlockByNumber` only · no transaction, no fork, no gate call

raw
- `findings/snapshots/s132-20270102T0225Z/am-mark-step-census.txt`
- `findings/snapshots/s132-20270102T0225Z/am-mark-accrual-law.txt`
- `findings/snapshots/s132-20270102T0225Z/am-mark-accrual-law-s130span.txt`
- `findings/snapshots/watch-s132-20270102T0221Z/` (alarm set)

harness new: `findings/harness/am-mark-step-census.py` (`<lo> <hi>` = enumerate every step;
`--accrual <lo> <hi>` = per-block Δt / Δta law)

## 0. Why this measurement existed (the class, named before it was measured — rule 126)

S131 recorded a standing debit in its own words: *"`mw` fell `3,768,275,868,043` over 104 blocks against
the recorded `−35,870,919,553` wei/blk projection (`−3,730,575,633,512`), **1.0 % larger**; the per-block
rate was **not** re-measured, so the 1.0 % is recorded **unfitted** (rule 151)."* An unfitted residual on the
column that carries the in-scope treasury's mark cannot be left as "drift" — a word, not a mechanism.

**Class C-132 (named before measuring):** *is the out-of-scope AM mark's decline (a) a continuous accrual in
**time**, (b) a per-**block** drip, or (c) discrete **share-mint** steps (the S146 fee-dilution law)?* The three
are separable by one measurement, and the answer decides whether every per-block rate in this record is a rate
at all. Routes out of the property, enumerated exhaustively: `totalAssets` steps, `totalSupply` steps,
treasury `balanceOf` steps, and the closed form `mw = floor(shares·ta/supply)` — a step in `mw` with all three
inputs constant is arithmetically impossible, so the four routes are complete.

## 1. OBSERVED (M-579) — the mark steps in **every** block, and never by flow

```bash
RPC=https://eth.drpc.org python3 findings/harness/am-mark-step-census.py 26761454 26761543
# PINS mw@26761454=31437971122360747710 mw@26761543=31437967892410003673 delta=-3229950744037 span_blocks=89
# SUMMARY steps=89 lo=26761454 hi=26761543 blocks=89 sum_d_mw=-3229950744037 total_d_mw=-3229950744037 reconciles=True
# KIND ASSET_STEP count=89 sum_d_mw=-3229950744037
```

- **89 steps in 89 blocks** — there is no block in the span in which the mark did not move.
- **89/89 are `ASSET_STEP`**: `d_shares = 0`, `d_supply = 0`, `d_ta ≠ 0` on every one. **Zero** `FEE_MINT`,
  **zero** `BURN`, **zero** `MIXED` ⇒ no fee share was minted and no share moved in the span, so the S146
  dilution law is **not** the mechanism of this decline (it remains the mechanism of the *step* events it
  describes).
- The 89 per-step `d_mw` values sum to the pin delta **exactly** (`reconciles=True`), so the enumeration is
  complete: nothing moved outside a step.
- `IDENTITY … residual=0` at **all 91 touched pins** (every step block and its predecessor) for
  `mw == floor(shares·totalAssets/totalSupply)`, i.e. the treasury is a passive ERC4626 holder and the mark is
  a pure function of the three vault quantities (extends rule 89).

## 2. OBSERVED (M-580) — the step is proportional to **Δ block time**, not to blocks

```bash
RPC=https://eth.drpc.org python3 findings/harness/am-mark-step-census.py --accrual 26761454 26761543
# BLOCK 26761511 dt=24 d_ta=-4587436369982 d_per_s=191143182082.6 annual_pct=0.300002082
# SUMMARY blocks=89 dt_histogram=[(12, 88), (24, 1)] annual_min=0.300002062 annual_median=0.300002077
#         annual_max=0.300002093 spread_ppb=101.599 outliers_gt_1ppm=0
```

`d_ta` over the span takes exactly **three** values, not a distribution:

| value | count | Δt |
|---|---|---|
| `−2,293,718,184,991` | 58 | 12 s |
| `−2,293,718,184,992` | 30 | 12 s |
| `−4,587,436,369,982` | 1 (block **26,761,511**) | **24 s** |

- The single 24 s block accrues `−4,587,436,369,982` = **exactly `2 × 2,293,718,184,991`**. A per-block drip
  would have produced the same value at 12 s and 24 s; it did not. **The step is time-denominated (M-580).**
- `d_ta/Δt = 191,143,182,082.6 wei/s` is **identical** in the two spans measured 89 blocks apart
  (`am-mark-accrual-law-s130span.txt`, same `d_per_s` to 0.1 wei), so the base of the accrual is constant
  over at least 194 blocks.
- The annualized figure is **not** constant but rises monotonically: `0.300002062 % → 0.300002093 %`, spread
  `101.599 ppb`, `outliers_gt_1ppm=0`. The spread is **arithmetic, not noise**: `89 × 2,293,718,184,991 /
  2.0092833e21 = 1.016e−7 = 101.60 ppb`, exactly the relative decline of the *net* denominator over the span.
  A constant absolute slope divided by a falling net ⇒ the % vs net rises by exactly that amount.
  Second span confirms the same identity: `105 × 2,293,718,184,991 / ta = 1.199e−7 = 119.86 ppb`
  vs measured `119.864 ppb`.

## 3. OBSERVED (M-581) — the s131 "+1.0 %" is two factors, reproduced to **43 wei**

Recorded s131 delta: `mw` fell `3,768,275,868,043` over 104 blocks. The window
`[26,761,350, 26,761,453]` contains **one dt=24 block** (`26,761,404`) ⇒ **105 block-times** of accrual in
104 blocks.

```
treasury_share_frac        = 2,844,611,436,591,447,877,984 / 181,806,589,281,648,310,317,722 = 0.015646360496784178
per-12 s mw step           = 0.015646360496784178 × 2,293,718,184,991 = 35,888,341,600.4
105 block-times            =                     3,768,275,868,000
recorded s131 delta        =                     3,768,275,868,043   ⇒ residual 43 wei
s131 ratio to projection   = 3,768,275,868,043 / (35,870,919,553 × 104) = 1.010106
105 block-times × new slope / same projection                            = 1.010106
```

So the "+1.0 %" decomposes **exactly** into (i) **105/104 = +0.96 %** — the extra block-time of the sample
window, and (ii) `35,888,341,600 / 35,870,919,553 = 1.000486` ⇒ **+0.0486 %** — the slope itself being a
secant over an older (smaller) base. The product is `1.010106`, which is the recorded number to six decimals;
the remaining `43 wei` is the floor in 104 successive recomputations. **Residual CLOSED (rule 151 discharged).**

## 4. INFERRED / HYPOTHESIS

- **INFERRED** — the accrual is denominated in a base that is **constant** while the *net* `totalAssets` falls
  (`d_ta/Δt` identical across 194 blocks at three decimal places, while `ta` falls 1.2e−7). That is the
  signature of `totalAssets = gross − unrealizedFee` with the fee accruing linearly on **gross** (the
  S147/S148 reading of `PlasmaVault.sol`), not on net. Consequence: **an "annual %" computed against net ta is
  not the fee parameter** — it is the parameter times `gross/net`, which drifts by the net decline.
- **HYPOTHESIS (falsifiable, not yet tested)** — the coefficient is **exactly 0.3 %/yr on gross**:
  `191,143,182,082.6 × 31,536,000 / 0.003 = 2.009297e21` vs net ta `2.009283e21` ⇒ implied gross exceeds net by
  `0.013813 stETH` = `6.9 ppm`, the accrual since the last fee reset. **Falsifier:** at the next gross step
  (deposit / withdrawal / market mark), `d_ta/Δt` must step by exactly `Δgross × 0.003 / 31,536,000`
  (= `95.13 wei/s per stETH`), and `implied_gross − net ta` must jump by the same `Δgross`. One deposit, one
  measurement, no new surface. This is a property of the out-of-scope vault, so it is recorded as a
  calibration fact, never as a candidate.

## 5. VERDICT

**NOT PAYABLE; S28 stands; nothing in the 11 in-scope addresses changes.** All four quantities read are the
out-of-scope AM's own (`maxWithdraw`, `totalSupply`, `totalAssets`, `balanceOf`); the in-scope treasury is a
passive holder whose identity closes to 0 wei at all 91 pins.

What the tick does buy is the retirement of a **standing methodological debit**: the record contains per-block
rates (`−35,870,919,553 wei/blk`, `−35,888,341,600 wei/blk`) that are legitimate only as **secants over a
stated Δt histogram**. Any future comparison of them without normalizing to block-time is off by ~1 % whenever
a 24 s block is present — which is why a 1.0 % "unfitted drift" survived 13 ticks. And S157/M-574's bound
re-pin trigger does **not** fire from this: `totalSupply` is constant (no fee mint), so `f*` moves only through
the `mw` term, which is now a **predicted** function rather than an observed one.

## 6. Per-tick alarm set (rule 102 — executed, not assumed)

`import Crypto, requests` **absent again at container start (16th consecutive tick s117..s132)**; installed
before the set (`pycryptodome 4.8.1`, `requests 2.34.2`). Then:

- `bash findings/harness/standing-watch.sh s132` → `WATCH 0x1985947 | impl_drift=0 wiring_drift=0
  soap_nonzero=0 dRate_bad=0 pause_disagree=0 emerg_not_owner=0`, five sub-probes `rc=0`, pause
  **24/52 of 76**, `WIRING GREEN`; surplus `708.639481` / `898.585890` byte-identical to s65..s131; stETH
  `float 0.025635320984763933` **bit-identical to s129/s130/s131** ⇒ no rebase since 26,757,377.
- `RPC=https://eth.drpc.org python3 findings/harness/param-watch.py` → `PARAM 0x1985948 | keys=75 drift=1
  new=0`, where the drift is the **already-recorded s130 fee move** (`9,271,774,321,361,920 →
  7,368,655,560,654,280`, rule 180), not a new one.
- `python3 findings/harness/fee-event-series.py` → `FEE-SERIES 26761544 | withdraw_fee_moves=0
  request_fee_moves=0 last_withdraw_move=26761323 window=[26761454,26761544] events=0` — a **COUNT**: 0 moves
  over 90 blocks. Re-run to persist the raw (`snapshots/s132-.../fee.raw`) advanced the cursor by another
  **27 blocks** with `withdraw_fee_moves=0 request_fee_moves=0` over `[26,761,545, 26,761,571]` ⇒ fee
  **0.736866 %** (`7,368,655,560,654,280`), set at 26,761,323, has held **248 blocks** with **0** moves.
- Bound re-pin trigger (S157/M-574): fee quiet **and** `totalSupply`/`idle` unmoved ⇒ deliberately **not**
  re-run (rule 146: quote the count, not "unchanged").

## 7. METHOD (binding, extends the set to 194)

- (**193**) **A per-block rate is a secant, and a secant is only a rate once its Δt histogram is printed.** A
  quantity that accrues in time moves on *every* block, so "N blocks × per-block slope" silently assumes every
  block is 12 s; one 24 s block in a 104-block window is +0.96 % — large enough to be read as "drift", "an
  event", or "a fitting error" (it was read as the third for 13 ticks). Enumerate steps first
  (`am-mark-step-census.py <lo> <hi>`), then normalize by Δt (`--accrual`). Corollary: if every block steps, the
  quantity has **no** event structure and any event-attribution of it is a category error.
- (**194**) **A ratio that drifts monotonically over a window is usually an identity, not a measurement error.**
  `annual_pct` rose by exactly `101.599 ppb` across 89 blocks = `89 × slope / ta` = the net denominator's own
  decline. Before fitting a residual to noise, compute the arithmetic drift of the ratio: constant numerator over
  a monotone denominator *must* drift by exactly that amount (spread_ppb is the witness). A residual that equals
  an identity is closed, and the fee parameter is the **absolute slope**, never the ratio.
