# S77 — THE ERA CLOSE CENSUS: 6 closes in 20 days, max exit gap 0.0489 % of LP (10× under the fee)

Tick `s50` · 2026-12-28T04:44Z sandbox clock (prior tick stamps run ~2 h ahead of this clock;
order by file position, see the clock note in `decisions.md`) · stage `post_window_readonly` ·
**READ-ONLY** (`eth_getLogs` / `eth_call` / `eth_getTransactionReceipt` / `eth_blockNumber` only;
no transaction, no fork, no gate op, no grant action) · head `26,726,518` (`eth_blockNumber`, drpc).

Work item (procedure rank a): S76/M-260 sampled only two 10 k-block windows and left the
formula question open ("does the rate numerator `N` follow `GLPB` at a close?"). This tick
enumerates **every** router `CloseSwap` in the whole era `24,400,000–24,900,000` and measures the
exit gap at each close boundary. New harness **`findings/harness/era-close-gap-census.py`**.
Raw: `findings/snapshots/era-close-20261228T0444Z/`.

Commands (verbatim):

```bash
RPC_LOGS=https://rpc.mevblocker.io RPC_CALL=https://eth.drpc.org \
  python3 findings/harness/era-close-gap-census.py 24400000 24900000
# coarse independent sweep (step 20,000) and the per-close ΔN / open-swap tables:
#   see findings/snapshots/era-close-20261228T0444Z/{sweep,delta,adj,rule}.txt
```

Definitions: `N = ipstETH.totalSupply * router.getIpTokenExchangeRate(stETH) / 1e18`,
`GLPB = AmmTreasuryEth.getLiquidityPoolBalance()`, `gap = N − GLPB`,
`ratio = gap / N`. A redeemer is paid `0.995 × N` out of `GLPB`, so **payable ⇔ ratio > 0.005**
(the 0.5 % redeem fee, `redeemFeeRate = 5e15`).

---

## M-263 (OBSERVED) — the era contains exactly 6 `CloseSwap` events; the census is a superset of S76

`eth_getLogs` over `24,400,000–24,900,000` (50 × 10 k windows, 5 per POST, **0 failed windows**),
`address = ROUTER`, `topic0 = 0xce32d7dd…` (computed `CloseSwap(uint256,address,uint256,address,uint256,uint256)`):

| block | swapId | amount (stETH) | fee (stETH) | tx |
|---|---|---|---|---|
| 24,439,473 | 1378 | — | — | `0x1cf6617c…15f4` |
| 24,448,850 | 463 | — | — | `0x20d89ba7…62b2` |
| 24,598,197 | 169 | 1.896435599709112634 | 0.001 | `0xcd629d3f…c1ed` |
| 24,820,225 | 170 | 1.896435599709112634 | 0.001 | `0x79a404bc…3066` |
| 24,848,437 | 171 | 1.896435599709112634 | 0.001 | `0x3bfdfbef…0d40` |
| 24,848,568 | 172 | 1.896435599709112634 | 0.001 | `0x7d3ed20c…53cf` |

`amount`/`fee` are decoded from data words 3/4 of the verified layout
`(swapId indexed, asset, timestamp, account, amount, fee)` — reproduced for swap 169 by dumping
the receipt: `word0 = 0xae7ab965…7fe84` (stETH), `word1 = 1772797451`, `word2 = 0x907ae230…c49f`,
`word3 = 1896435599709112634`, `word4 = 1e15` (matches S76 exactly).

**Positive control:** the 4 blocks S76 found in two 10 k windows (169/170/171/172) are all present
here, and no additional close exists outside them ⇒ the era enumeration is complete for the filter
`address = ROUTER, topic0 = CloseSwap`. (Swaps 1378 and 463 are the era's earlier, tiny closes.)

## M-264 (OBSERVED) — the era maximum exit gap is 0.0489 % of LP, measured two independent ways

Per-close boundary table (`snapshot(b−1)`, `snapshot(b)`):

| close block | gap(b−1) wad | gap(b) wad | ratio(b−1) ppm | ratio(b) ppm | ΔGLPB wad |
|---|---|---|---|---|---|
| 24,439,473 | +13,826,007,883,485,384 | +13,825,732,613,575,595 | 63 | 63 | −237,060,888,161 |
| 24,448,850 | +7,132,418,952,070,943 | +7,131,517,651,991,726 | 32 | 32 | −238,200,533,180 |
| 24,598,197 | −96,435,048,308,402,068 | −80 | −466 | −1 | −106,077,578,731,032,135 |
| 24,820,225 | **+100,130,067,134,419,310** | +40,176,341,060,056,188 | **489** | 196 | +59,953,988,430,435,111 |
| 24,848,437 | +51,189,671,755,427,019 | +29,534,690,200,532,226 | 248 | 143 | +21,655,177,191,009,624 |
| 24,848,568 | +29,566,447,568,569,703 | −89 | 143 | −1 | +29,566,459,892,030,261 |

Independent check — a 26-point coarse sweep (step 20,000) over the same era, which does **not**
assume anything about close boundaries:

```
24,400,000  112 ppm    24,620,000    0 ppm    24,760,000  345 ppm
24,420,000  137 ppm    24,640,000   11 ppm    24,780,000  393 ppm
24,440,000   62 ppm    24,660,000  111 ppm    24,800,000  439 ppm
24,460,000  −16 ppm    24,680,000  158 ppm    24,820,000  488 ppm   <- max
24,480,000  −93 ppm    24,700,000  206 ppm    24,840,000  230 ppm
24,500,000 −182 ppm    24,720,000  251 ppm    24,860,000   −1 ppm
24,520,000 −286 ppm    24,740,000  298 ppm    24,880,000   −1 ppm
24,540,000 −345 ppm                          24,900,000    0 ppm
24,560,000 −419 ppm
24,580,000 −481 ppm
24,600,000    0 ppm
```

**OBSERVED:** both methods put the era maximum at **489 ppm = 0.0489 % of LP** (gap
`+1.0013e17` wad, `N = 204,707.59 stETH`) at block 24,820,224 — the block immediately before
swap 170 closed. The coarse sweep gives 488 ppm at 24,820,000, i.e. agreement to 1 ppm, and the
ramp is monotone inside every inter-close segment (`0 → 11 → 111 → 158 → 206 → 251 → 298 → 345 →
393 → 439 → 488 ppm` over 24.62 M → 24.82 M), which is the M-256 drift structure. The era maximum
therefore sits at a close boundary, as assumed, and is **10.2× below the 5,000 ppm fee threshold**.

## M-265 (OBSERVED) — `N` is CARRIED at 5 of 6 closes; the "N follows GLPB when the book empties" rule is REFUTED

For each close, compare `ΔN` over `[b−2,b−1]`, `[b−1,b]` (the close block) and `[b,b+1]`. If the
close merely carries the accrued rate, the middle ΔN equals its neighbours (normal per-block drift,
≈1e11–5e11 wad). If the close re-writes the rate, the middle ΔN is orders of magnitude larger.

| swap | block | ΔN prev | **ΔN at close** | ΔN next | ΔGLPB at close | verdict |
|---|---|---|---|---|---|---|
| 1378 | 24,439,473 | −512,330,797,751 | −512,330,797,950 | −512,330,805,109 | −237,060,888,161 | **carried** |
| 463 | 24,448,850 | −1,139,500,595,096 | −1,139,500,612,397 | −1,139,500,630,295 | −238,200,533,180 | **carried** |
| 169 | 24,598,197 | −790,985,723,861 | **−9,642,530,422,630,147** | −237,202,690,563 | −106,077,578,731,032,135 | **WRITTEN** (−0.0096 stETH) |
| 170 | 24,820,225 | +262,356,062,791 | +262,356,071,989 | +190,777,565,898 | +59,953,988,430,435,111 | **carried** |
| 171 | 24,848,437 | +195,636,106,497 | +195,636,114,831 | +9,101,150,729 | +21,655,177,191,009,624 | **carried** |
| 172 | 24,848,568 | +9,105,116,116 | +12,323,460,469 | −235,182,629,322 | +29,566,459,892,030,261 | **carried** |

`getBalancesForOpenSwap()` (collatPF, notionalPF, collatRF, notionalRF) before → after each close:

```
swap 1378  [0,0,1.8e18,1800e18]        -> [0,0,1.8e18,1800e18]        (book unchanged)
swap  463  [0,0,1.8e18,1800e18]        -> [0,0,1.8e18,1800e18]        (unchanged)
swap  169  [0,0,1.8e18,1800e18]        -> [0,0,0,0]                   BOOK EMPTY
swap  170  [0.45e18,450e18,0.8e18,400e18] -> [0.45e18,450e18,0,0]     rf leg released
swap  171  [0.45e18,450e18,0,0]        -> [0.25e18,250e18,0,0]        (a 250/250 pf swap appeared)
swap  172  [0.25e18,250e18,0,0]        -> [0,0,0,0]                   BOOK EMPTY
```

**Falsification test of the obvious rule** ("the rate is re-written when the pool's open-swap book
becomes empty"): it predicts a write at 169 **and** at 172, and none elsewhere. **Swap 172 empties
the book** (`openSwap → (0,0,0,0)`) yet `ΔN` at 24,848,568 is `+1.23e10` wad — indistinguishable
from its neighbours — so **`N` is carried there and the rule is REFUTED**. Identity is restored at
172 by `GLPB` *rising* `+0.0296 stETH` to meet the carried `N` (gap `+29,566,447,568,569,703 → −89`),
whereas at 169 identity is restored with `GLPB` *falling* `−0.1061 stETH` while `N` is written down
`−0.0096 stETH`.

**INFERRED (answers S76's residual UNKNOWN):** there is **no general rule that `N` follows `GLPB` at
a close**. At a close the settlement moves `GLPB` and the rate numerator `N` stays at its accrued
value, so the identity gap absorbs the entire `ΔGLPB` (this is why a positive gap shrinks when
collateral is released into the pool at 170/171 and a negative gap is erased when the AM leg is
settled out at 169). The single `N` write (swap 169, `−0.0096 stETH` = 4.7e-8 of the pool) is an
**exception with UNKNOWN cause**; "the book emptied" does not explain it (172 refutes that).

## M-266 (INFERRED) — payability, with the size argument: a payable close would need ~1,023 stETH of GLPB movement

Payable requires `gap > 0.005 × N`. At the era's scale `N ≈ 204,700 stETH`, so a **single close would
have to move `GLPB` by ≈ 1,023 stETH** in the favourable direction (that is the fee threshold in
absolute terms). Observed close sizes:

- largest `|ΔGLPB|` at a close in 20 days: **0.1061 stETH** (swap 169) — ~9,600× short;
- largest positive gap any close produced: **0.0489 % of N** (`+1.0013e17` wad) — 10.2× short;
- total open-swap collateral carried by the pool in the era: ≤ 1.8 stETH notional-equivalent legs
  (`collatRF 1.8e18`, `collatPF 0.45e18`), i.e. the collateral that a close can release is ~1e-5 of
  the fee threshold.

Additionally, a close is not attacker-triggerable: `closeSwapsStEth` requires a signed
`CloseSwapRiskIndicatorsInput` (65-byte sig, expiry) checked against the owner-gated `messageSigner`
(S8/S23, M-009), and `openSwap*` is pause-blocked `IPOR_012` at head. A redeemer also cannot time a
close block from outside (closes are submitted by swap owners/keepers; the earliest a third party
could react is the next block, and the gap decays only ~4.75e11 wad/block, so the value is already
fixed at the close).

**Conclusion: the close-driven exit-gap class is CLOSED for the era `24.4 M–24.9 M` with a 10×
measured margin and a ~9,600× size margin. No payable path. S28 verdict unchanged.**

## Method notes (binding)

1. **Bound a class by enumerating its events, not by sampling windows.** S76's two 10 k windows
   found 4 closes; the full 500 k-block enumeration found 6. The extra two were harmless, but a
   sampled window cannot support "all closes are X".
2. **Test a rule against the case that should break it.** The "book empties ⇒ rate re-written" rule
   looked confirmed at 169; swap 172 is the counter-example that refutes it. Always find the second
   instance of the trigger before promoting a mechanism.
3. **Carried-vs-written is a three-point test, not a two-point one.** A single `ΔN` at a close is
   meaningless without the neighbouring blocks' `ΔN` — per-block accrual (1e11 wad) and a real write
   (1e16 wad) differ by 5 orders of magnitude, and only the neighbour comparison separates them.
4. **Convert ppm to absolute units before declaring "not payable".** 489 ppm of a 204,700 stETH pool
   is 100 stETH-equivalent of headroom to the fee — the size argument (a close must move `GLPB` by
   ~1,023 stETH) is stronger than the percentage alone.

## Verdict

Era close census complete (6/6 closes, 0 failed log windows). Max exit gap **0.0489 % of LP**,
fee threshold **0.5 %**, margin **10.2×**; a payable close would need ~1,023 stETH of `GLPB`
movement vs 0.106 stETH observed. `N` is carried at closes (5/6) and written once (169) for an
UNKNOWN reason; the "book empty ⇒ write" rule is refuted by 172. **No insolvency, no over-payout
path, not payable.** S28 verdict unchanged. Execution stays paused (post-window); renewal is
operator-held (`findings/RENEWAL-REQUEST.md`); the agent never issues/edits/extends a grant.
