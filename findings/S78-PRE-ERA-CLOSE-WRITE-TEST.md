# S78 — the close-write rule, tested out of sample: 13 closes, 3 tight gaps, 0 payable

Tick `s51` · 2026-12-28T05:03Z sandbox clock (prior tick stamps run ~2 h ahead of this clock; order by
file position, see the clock note in `decisions.md`) · stage `post_window_readonly` · **READ-ONLY**
(`eth_getLogs` / `eth_call` / `eth_getBlockByNumber` / `eth_getTransactionByHash` /
`eth_getTransactionReceipt` / `eth_blockNumber` only; no transaction, no fork, no gate op, no grant
action) · head `26,727,629` (`0x197d0cd`, drpc = publicnode = mevblocker at scan time).

Work item (procedure rank a): S77/M-265 left one residual UNKNOWN — *what decides whether the stETH
rate numerator `N` is written or carried at a swap close?* — and queued the cheapest next probe: run the
three-point test on closes **outside** the 24.4M–24.9M era. This tick (1) enumerates every close in two
further windows, (2) re-labels all 13 known closes with an **identity-band** test instead of the ΔN
threshold, (3) decomposes each tight gap into ΔN vs ΔGLPB, and (4) re-bounds payability on the enlarged
sample. New harness **`findings/harness/pre-era-close-write-test.py`**.
Raw: `findings/snapshots/pre-era-close-20261228T0503Z/`.

Commands (verbatim):

```bash
# in-sample calibration against the known era ground truth (only swap 169 writes)
RPC_CALL=https://eth.drpc.org python3 findings/harness/pre-era-close-write-test.py --era

# out-of-sample window 1: 23,880,000-24,399,999 (8 closes)
RPC_LOGS=https://rpc.mevblocker.io RPC_CALL=https://eth.drpc.org \
  python3 findings/harness/pre-era-close-write-test.py 23880000 24399999

# out-of-sample windows 2 and 3 (zero closes; mevblocker, 10 k windows, 5 per POST)
RPC_LOGS=https://rpc.mevblocker.io RPC_CALL=https://eth.drpc.org \
  python3 findings/harness/pre-era-close-write-test.py 24900000 25400000
RPC_LOGS=https://rpc.mevblocker.io RPC_CALL=https://eth.drpc.org \
  python3 findings/harness/pre-era-close-write-test.py 25400000 26727700

# identity bands, decomposition, timestamps, event sets, book:
#   findings/snapshots/pre-era-close-20261228T0503Z/{identity-labels,fine-24067059,
#   timestamps,receipt-topics,book-test,raw-snapshots}.txt
```

Definitions unchanged from S77: `N = ipstETH.totalSupply() * router.getIpTokenExchangeRate(stETH) / 1e18`,
`GLPB = AmmTreasuryEth.getLiquidityPoolBalance()`, `gap = N − GLPB`, `ratio = gap/N`, payable ⇔ `ratio > 0.005`.
**Identity band:** the lens is `half_up(GLPB*1e18/supply)` (S70/M-229), so if the rate is derived from the
*current* balance then `gap ∈ [0, supply/2e18]` (≤ 99 wei on this pool); a `gap` of 1e15–1e17 means the
rate is **stale**, i.e. `N` is carried from an earlier accrual state.

---

## M-267 (OBSERVED) — the close census extends: 8 more closes in 23.88M–24.40M, and **none at all** after 24,848,569

| window | windows scanned | failed | CloseSwap logs |
|---|---|---|---|
| 23,880,000–24,399,999 | 52 × 10 k | 0 | **8** in 7 blocks |
| 24,900,000–25,399,999 | 50 × 10 k | 0 | **0** |
| 25,400,000–26,727,700 | 133 × 10 k | 0 | **0** |

The 8 new closes (`address = ROUTER`, `topic0 = 0xce32d7dd…` = `CloseSwap(uint256,address,uint256,address,uint256,uint256)`):

| block | swapId | amount (wad) | fee (wad) | tx |
|---|---|---|---|---|
| 23,966,779 | 166 | 280,247,995,095,495,757 | 1e16 | `0x9218a29b…36d4` |
| 24,066,887 | 167 | 569,800,567,517,330,700 | 1e16 | `0x2f3c29e7…11be` |
| 24,066,893 | 1375 | 607,857,341,000,000,000,000 | 2.5e16 | `0x05a6391a…1f9b` |
| 24,067,059 | 168 | 666,956,603,491,130,794 | 1e16 | `0xd7c627af…a519` |
| 24,167,252 | 461 | 245,847,126,000,000,000,000 | 2.5e16 | `0x862efc25…1a8f` |
| 24,178,163 | 1376 + 462 | 223,892,768e18 / 112,891,009e18 | 2.5e16 | `0x43b5aeae…6805` |
| 24,276,406 | 1377 | 134,622,625,000,000,000,000 | 2.5e16 | `0x2756373e…8ba2` |

**Positive control (binding method rule, S75):** the same harness re-scanned 24,590,000–24,599,999 and
returned exactly 1 log — swap 169 at 24,598,197, tx `0xcd629d3f27cdd1090b1e8dc012b5b56e6e127cc5f23b0ea88a01c708baccc1ed`
(same tx as S77) ⇒ the filter is live inside this tick, so the two zero windows are a measured absence.
**INFERRED:** the stETH close path has been dormant for **1,879,131 blocks** (24,848,569 → 26,727,700,
≈ 261 days at 7.2 k blocks/day), consistent with `openSwap*` being pause-blocked (`IPOR_012`, S8/M-061).

## M-268 (OBSERVED) — identity-band labelling of all 13 closes: 3 land tight, 10 stay stale, and the two tight signs differ

Snapshot pairs `(b−1, b)`; `id` = `rate == floor(GLPB*1e18/supply)`.

| close | swap | gap(b−1) wad | gap(b) wad | id(b−1) | id(b) | class |
|---|---|---|---|---|---|---|
| 23,966,779 | 166 | −6,915,769,243,442,659 | −26,667,953,497,565,445 | F | F | stale |
| 24,066,887 | 167 | −54,903,838,561,460,617 | −12,682,311,954,320,072 | F | F | stale |
| 24,066,893 | 1375 | −12,682,718,789,515,414 | −12,682,800,156,559,177 | F | F | stale |
| **24,067,059** | **168** | −12,696,632,577,164,236 | **+10** | F | F | **TIGHT (+)** |
| 24,167,252 | 461 | −55 | −45 | T | T | tight |
| 24,178,163 | 1376+462 | −77 | +49 | T | F | tight |
| 24,276,406 | 1377 | −45 | −29 | T | T | tight |
| 24,439,473 | 1378 | +13,826,007,883,485,384 | +13,825,732,613,575,595 | F | F | stale |
| 24,448,850 | 463 | +7,132,418,952,070,943 | +7,131,517,651,991,726 | F | F | stale |
| **24,598,197** | **169** | −96,435,048,308,402,068 | **−80** | F | T | **TIGHT (−)** |
| 24,820,225 | 170 | +100,130,067,134,419,310 | +40,176,341,060,056,188 | F | F | stale |
| 24,848,437 | 171 | +51,189,671,755,427,019 | +29,534,690,200,532,226 | F | F | stale |
| **24,848,568** | **172** | +29,566,447,568,569,703 | **−89** | F | T | **TIGHT (−)** |

Decomposition (Δ over `[b−1, b]`, raw values in `raw-snapshots.txt`):

| close | ΔN wad | ΔGLPB wad | ΔAM position (maxWithdraw==convertToAssets(shares)) | result |
|---|---|---|---|---|
| 24,067,059 | **+26,191,530,715,252** (≈160× the ±1.6e11 rate drift) | −12,670,441,046,448,994 | −244,367,248,333 (drift only; shares unchanged) | gap → **+10** |
| 24,598,197 | **−9,642,530,422,630,147** | −106,077,578,731,032,135 | **−2,085,592,764,536,932,818**; AM shares 19,918,391,658,363,991,464,249 → 19,720,375,751,853,146,692,496 | gap → **−80** |
| 24,848,568 | +12,323,460,469 (drift) | **+29,566,459,892,030,261** | −235,182,629,377 (drift only) | gap → **−89** |

**OBSERVED consequences:**
1. `gap(b) ∈ [0, 99]` (inside the half-up band ⇒ the rate was re-derived from the current balance) happens
   at **exactly one** close in 13: `24,067,059` (+10).
2. `gap(b) ∈ [−99, −1]` (⇒ `N` carried, `GLPB` arrived on it) happens at **two**: `24,598,197` (−80) and
   `24,848,568` (−89). This **confirms S77/M-265's reading of swap 172** with an independent test (ΔN there
   is pure drift, 1.2e10, while ΔGLPB +2.9566e16 supplies the whole gap) and shows the two "restoring" closes
   are *not* of the same kind.
3. At `24,067,059` the restoring move is split: GLPB falls by 1.2670441e16 **and** `N` is nudged up 2.6191e13
   (a real, 160×-drift write in the numerator), landing the gap at +10 rather than exactly 0.
4. `24,598,197` is also the only close of the 13 whose receipt carries events the others lack
   (`0xbb92eb75`, `0xfbde797d`, 12 logs vs 3–6) and the only one that moved the AM vault (2.086 stETH of
   shares burned) — i.e. the only close that settled *through* the AM vault.

## M-269 (OBSERVED) — every simple rule for "when is N written" is refuted out of sample

All rules scored against the M-268 identity labels over the full 13-close sample (writes =
{24,067,059, 24,598,197, 24,848,568}); "fits" counts closes where the prediction equals the observation.

| candidate rule | fits | refuting closes |
|---|---|---|
| `R-book` write ⇔ `getBalancesForOpenSwap() == (0,0,0,0)` | untestable | **UNKNOWN — the selector empty-reverts at all 13 close pins** (M-272.1) |
| `R-outbig` write ⇔ ΔGLPB < 0 and │ΔGLPB│ > 1e15 | **11/13** | false positive 24,066,887 (ΔGLPB −4.2222e16, gap stays stale); false negative 24,848,568 (ΔGLPB **+**2.9566e16, tight) |
| `R-am` write ⇔ │ΔAM position│ > 1e15 | **11/13** | false negatives 24,067,059 (tight, ΔAM = 2.44e11 = drift) and 24,848,568 (ΔAM = 2.35e11 = drift) |
| `R-sign` write ⇔ ΔGLPB > 0 | 8/13 | writes occur with both signs (24,067,059 and 24,598,197 are negative-ΔGLPB; 24,848,568 is positive) |
| `R-time` write ⇔ first close after a UTC-day boundary | n/a | **REFUTED** by timestamps: writes at 08:49:35, 11:44:11, 09:56:23 UTC; non-writes at 08:04, 08:14, 08:15, 08:25, 13:52, 15:47, 20:56 (no day-phase structure) |
| `R-events` write ⇔ a distinguishable event/topic set | n/a | **REFUTED**: writing txs 24,067,059 and 24,848,568 have the *identical* topic multiset to non-writing txs (`0x9d9c9092`×2, `0xce32d7dd`×1, `0xddf252ad`×2), and identical input length (1220 B) |

Also refuted as a decision variable: │ΔGLPB│ magnitude — `24,820,225` moves +5.9954e16 and stays stale while
`24,848,568` moves +2.9566e16 and lands tight, i.e. a **smaller** move produces the write.

**INFERRED:** with ΔGLPB, ΔAM, sign, wall-clock, event set, calldata size and the open-swap book all excluded,
the deciding condition lives in state not exposed by these probes (most likely the treasury's own accrual
timestamp / stored accrued balance used by the close path). **UNKNOWN**, and *not* worth a further tick on
payability grounds: every tight gap lands within ±100 wei of the balance, so a "write" can only move `N` by
at most the stale gap that already exists — it cannot manufacture a payable deviation.

## M-270 (OBSERVED) — payability re-bounded on 13 closes: worst case 489 ppm against a 5,000 ppm fee

| sample | max positive ratio | where | margin to fee |
|---|---|---|---|
| era 24.4M–24.9M (S77/M-264) | **489 ppm** (0.0489 % of LP) | 24,820,224 | 10.2× |
| 23.88M–24.40M (this tick) | 63 ppm | 24,439,473 | 79× |
| 24.90M–head | no closes exist (M-267) | — | — |

`gap(b)` at every one of the 13 views is ≤ 1.0e17 wad = ≤ 0.049 % of `N`, so `0.995 × N < GLPB` always holds
(INFERRED, arithmetic on the OBSERVED values). No close in 1.88 M blocks ⇒ no attacker-timed path either.
**S28 verdict unchanged: no payable candidate.** This closes the S77 residual as far as payability is
concerned; the residual mechanism is recorded as UNKNOWN (M-269) and is not value-bearing.

## M-272 (OBSERVED, infra) — two provider/ABI facts for the record

1. `getBalancesForOpenSwap()` on `0x63395EDAF74a80aa1155dB7Cd9BBA976a88DeE4E` returns **empty revert data (0x)**
   at all 13 close pins (23,966,779 … 24,848,568), while S77/M-253 read `(0,0,1.8e18,1800e18)` at 24,726,190.
   **UNKNOWN** why; the honest statement is that the book is *not* readable at these pins, so `R-book` stays
   untestable rather than refuted.
2. `rpc.mevblocker.io` serves deep `eth_getLogs` exactly as S65's correction says (10 k windows, 5 per POST,
   235 windows this tick, 0 failures), but `eth.drpc.org` **rejects JSON-RPC `eth_call` batches larger than 3**
   (`{"code":31,"message":"Batch of more than 3 requests are not allowed on free plan"}`; a 6-item POST surfaces
   as HTTP 400). The harness batches by 3 for that reason. `eth_call` singles are unaffected.

## Method rules added (binding)

1. **Label a write by the identity band, not by a ΔN threshold.** The S77 100× ΔN detector missed block
   24,067,059 (ratio 80×) even though the gap there collapses from −1.2697e16 to +10 wei — a ratio threshold
   tuned to one sample will mislabel the next.
2. **Decompose before attributing.** A tight gap can be produced by the numerator moving onto the balance
   (`gap ∈ [0, supply/2e18]`) *or* by the balance moving onto a carried numerator (`gap ∈ [−small, 0)`);
   the sign of the residual separates them and they are different code paths.
3. **A `getLogs` zero needs a positive control in the same run** — done here (S77's swap 169 re-found).

## Open threads (not value-bearing)

- M-269's deciding condition (state not exposed by these probes).
- M-272.1 `getBalancesForOpenSwap()` revert pins vs S77/M-253's successful read at 24,726,190.
