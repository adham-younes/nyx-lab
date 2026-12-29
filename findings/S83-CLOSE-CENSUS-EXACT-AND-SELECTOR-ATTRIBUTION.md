# S83 — the legacy close census is now EXACT (165 stETH closes / 163 blocks) and the 23 unknown-selector rows are attributed (none stETH)

Tick `s56` · 2026-12-29T00:2xZ sandbox clock · stage `post_window_readonly` · **READ-ONLY**
(`eth_getLogs`, `eth_getBlockByNumber`, `eth_getTransactionByHash`, `eth_getTransactionReceipt`,
`eth_call`; no transaction, no fork, no gate op). Head at start `26,735,438` (`0x197e74e`, drpc =
mevblocker = blastapi = publicnode).

New harnesses: `findings/harness/legacy-close-delta2.py` (4-call close delta, resumable),
`findings/harness/census-gap-rescan.py` (CloseSwap re-enumeration). Raw:
`findings/snapshots/legacy-close-delta-s56-20261229T0021Z/`,
`findings/snapshots/legacy-selector-attribution-s56-20261229T0021Z/`.

Work items (procedure rank a → the two open items in the s55 brief):

1. finish the 93-block retry so the 156-close census is exact (s55 lost them to HTTP 429);
2. attribute the 21 unknown-selector legacy closes + the Safe/transfer-nested rows (last open item of S81).

Commands (verbatim):

```bash
# M-294/M-295  positive control (3 blocks already measured by the 7-call harness) + the 85 blocks s55 lost
NYX_OUT=.../control.jsonl  NYX_THREADS=3 python3 findings/harness/legacy-close-delta2.py closes control.txt
NYX_OUT=.../delta-s56.jsonl NYX_THREADS=3 python3 findings/harness/legacy-close-delta2.py closes remaining.txt
# uniform re-measure of the whole 156 list (cross-check, 0 diffs)
NYX_OUT=.../full-156.jsonl NYX_THREADS=3 python3 findings/harness/legacy-close-delta2.py closes closes-input.txt
python3 findings/harness/legacy-close-delta2.py merge .../census-163.jsonl control.jsonl delta-s56.jsonl \
  delta-missing7.jsonl -- ../../legacy-close-delta-20261229T0006Z/delta-156.txt .../delta-retry2.txt
python3 findings/harness/legacy-close-delta2.py stats .../census-163.jsonl

# M-297  re-scan the 13 chunks the S80 census reported as HTTP 504, then the WHOLE legacy range
NYX_LOGS=https://rpc.mevblocker.io python3 findings/harness/census-gap-rescan.py failed-chunks.txt
NYX_LOGS=https://rpc.mevblocker.io python3 findings/harness/census-gap-rescan.py full-range.txt
```

---

## M-294 (OBSERVED) — the 4-call measure is byte-identical to the 7-call measure

`legacy-close-delta2.py` drops the lens read (`getIpTokenExchangeRate` reverts `IPOR_017` in this era)
and the open-swap book read (not an input to the close-delta identity), leaving **4 calls per pin**
(block timestamp, `getSoapIndicators`, `calculateAccruedIbtPrice`, `getLiquidityPoolBalance`), batched
3 per POST (drpc rejects `>3` with `{"code":31}`), 3 threads, endpoint rotation.

Positive control on three blocks already measured by the 7-call harness — **every field identical**:

| block | `dglpb` | `dsoap` | `dn` | `dsoap_drift` |
|---|---|---|---|---|
| 18,854,392 | −6,632,956,121,210,484,651 | −256,922,694,430,629,509 | −6,376,033,426,779,855,142 | −2,373,221,692,885 |
| 19,013,374 | +174,570,367,414,799,103 | +174,600,845,898,859,799 | −30,478,484,060,696 | +31,893,925,109,670 |
| 19,305,610 | +53,052,553,691,907,949 | +18,261,829,329,596,442 | +34,790,724,362,311,507 | +34,858,469,275,008 |

At scale: all **156** blocks of the s55 list were re-measured with the 4-call harness and compared with
the merged census — **156/156 identical, 0 field differences**.

## M-295 (OBSERVED) — the 93 blocks s55 lost are measured; the measurement census is complete

`retry.txt` (93 blocks, all HTTP 429 in s55) minus the 8 already recovered in `delta-retry2.txt` = 85
blocks, measured in one run: **85 ok / 0 error**. Census rows: 156 distinct blocks, 0 gaps.

## M-296 (OBSERVED) — statistics over the 156-block census (unchanged verdict, tighter distribution)

| statistic | s55 (66 blocks) | s56 (156 blocks) |
|---|---|---|
| `dGLPB == 0` at a close | 0 | **0** |
| `dsoap == 0` at a close | 0 | **0** |
| same sign | 64/66 | **154/156** |
| \|dsoap\|/\|dGLPB\| p10 / p50 / p90 / max | 0.455088 / 0.999992 / 1.000461 / 1.056242 | **0.999282 / 0.999984 / 1.000239 / 1.056242** |
| \|dN\|/N p50 / p90 / p99 / max | 0 / 5 ppm / 3,420 / 3,420 ppm | **0 / 0 / 77 / 3,420 ppm** |
| \|dsoap_close\|/\|dsoap_drift\| p10 / p50 / min | — / 21,755 / 19.1 | **1.62e3 / 2.66e4 / 19.1 @19,262,865** |

147/156 closes move `N` by **0 ppm** (below one part per million), 155/156 by ≤ 100 ppm. The single
3,420 ppm residual is still 18,854,392 (the close that removed 5,380.9 stETH of RF notional).

## M-297 (OBSERVED, CORRECTION) — "156" was a LOWER BOUND; the exact count is **165 closes / 163 blocks**

The S80 census left 13 fifty-thousand-block chunks at HTTP 504 (`full-life-census-precensus.txt`,
`full-life-census-retry.txt`). Re-scanning exactly those 13 chunks (65 × 10k windows, **0 failures**)
returned **46** CloseSwap logs — 26 stETH, 10 USDC, 5 USDT, 5 DAI — of which **7 stETH blocks were
absent from the 156 list**:

```
19616748 0x472551b0..c785c0 swapId=50   19638265 0xe09bb430..069e3b swapId=40
19618391 0xc780f876..7d734d swapId=51   22583514 0x3956bfcc..73455 swapId=143
19624178 0xb2d83fb2..d09f4 swapId=52   22583517 0x119abbba..faab6a swapId=144
                                        23231164 0x33ab290a..3487d2 swapId=157
```

Then the **whole legacy range was re-enumerated independently** (18,307,251 → 23,876,360, the router's
birth block to the impl upgrade): **557 windows, 0 failures, 370 CloseSwap logs** =
**stETH 165, USDC 90, USDT 75, DAI 40**. The stETH logs sit in **163 distinct blocks** (two blocks close
two swaps in one tx: 20,748,409 swaps 86/87 and 21,449,221 swaps 107/108), and that block set equals
the census block set **exactly — 163/163, 0 missing, 0 extra**. The census is therefore **exact**, not a
lower bound: every stETH close in the legacy era is measured.

Corrected per-asset legacy totals (S81 quoted 69/69/31 for USDC/USDT/DAI; those were lower bounds):
**stETH 165 · USDC 90 · USDT 75 · DAI 40 = 370 close logs.**

## M-298 (OBSERVED) — statistics over the exact census (163 blocks / 165 closes)

| statistic | value |
|---|---|
| closes measured (blocks) | **163** (165 close logs) |
| \|dsoap\|/\|dGLPB\| p10 / p50 / p90 / max | **0.999180 / 0.999981 / 1.000211 / 1.056242** |
| same sign | **160 / 163** |
| \|dN\|/N p50 / p90 / p99 / max | **0 / 0 / 113 ppm / 3,420 ppm @18,854,392** |
| closes with \|dN\|/N ≤ 1 ppm / ≤ 100 ppm | **153 / 161** |
| \|dsoap_close\|/\|dsoap_drift\| p50 / min | **2.66e4 / 19.1 @19,262,865** |
| closes above the 5,000 ppm redeem fee | **16 / 163** — 1 overpay, 15 underpay |
| worst overpay | **+5,350 ppm @19,468,269** (soap −2.6086 stETH, N 487.553 stETH) |
| worst underpay | **−17,342 ppm @19,305,610** |
| N range | 225.21 … 1,869.37 stETH |
| era span | 18,838,568 → 23,782,123 |

**INFERRED:** M-290 is unchanged and stronger with the full sample — a close moves `GLPB` and `soap` by
the same wei amount (median ratio 0.999981), so `N = GLPB − soap` is conserved (0 ppm at the median,
≤100 ppm in 161/163). Five of the 7 newly measured closes sit at ratio ≈ 1.000 with 0 ppm (19,616,748
1.000012, 23,231,164 0.999983); the two exceptions are consecutive blocks **22,583,514 (ratio 0.503183,
77 ppm)** and **22,583,517 (0.124687, 113 ppm)** — a close whose `GLPB` move (0.0137 stETH) and `soap`
move (−0.0069 stETH) differ in sign, which is now the p99 of the census. Both are far inside the 5,000
ppm fee. Payability is unchanged: 1 close in the overpay direction exceeds the fee and its net is +350
ppm (M-292), 15 are in the underpay direction, and closes are signer-gated while `openSwap*` is paused
`IPOR_012`. **No payable candidate; S28 verdict unchanged.**

## M-299 (OBSERVED) — the 23 unknown-selector rows are ALL non-stETH closes; attribution complete

Selectors recomputed locally with keccak256 (openchain's signature database as the cross-check; every
one is a MATCH on the recomputed 4-byte selector):

| selector | signature | rows | asset of the emitted `CloseSwap` |
|---|---|---|---|
| `0x1b3fbad4` | `closeSwapsUsdc(address,uint256[],uint256[])` | 12 | USDC (selector) |
| `0xf41ee124` | `closeSwapsDai(address,uint256[],uint256[])` | 5 | DAI (selector) |
| `0x6d19dd64` | `closeSwapsUsdt(address,uint256[],uint256[])` | 4 | USDT (selector) |
| `0xa9059cbb` | `transfer(address,uint256)` on **0x49bc3cec…1cea** (6,608 B, no EIP-1967 impl/admin slot) | 1 | **USDC** (event: swapId 1288, 5,194.73 USDC, `CloseSwap` emitted by the router 0x16d10400…, not by 0x49bc3cec) |
| `0x6a761202` | `execTransaction(...)` on Safe **0x565ea43e…13b5**, `to` = router, inner `0xa5450264` = `closeSwapsUsdc(address,uint256[],uint256[],(tuple,tuple))` | 1 | **USDC** (event: swapId 1339, 224.203 USDC) |

⇒ 21 legacy-signature rows = **12 USDC + 5 DAI + 4 USDT**; the Safe row is a modern-signature **USDC**
close nested one level deeper than the census unwrapped; the "transfer" row is a helper contract whose
function shares the ERC-20 `transfer` selector and which called the router itself. **0 of the 23 are
stETH**, so the stETH census was never contaminated by them — S81's last open item is closed.

Residual (UNKNOWN, harmless): the name of helper 0x49bc3cec…1cea. Its role is measured (it is the
`to` of a tx that ends in a router `CloseSwap` for USDC), its label is not.

---

## Run integrity

| run | windows/blocks | failures |
|---|---|---|
| gap re-scan (13 chunks) | 65 windows | **0** |
| full re-enumeration 18,307,251–23,876,360 | 557 windows | **0** |
| close delta, 85 lost blocks | 85 closes | **0** |
| close delta, uniform re-measure | 156 closes | **0** |
| close delta, 7 newly found blocks | 7 closes | **0** |

Method notes (binding): (15) a census count is only exact if the failed windows are re-scanned and the
result is *set-compared* against the census — "the retry finished" is not evidence; (16) an event's
`asset` field attributes a row even when the entry-point selector is unknown, so attribute by event
before guessing names; (17) a 4-byte selector is attributed only after recomputing keccak locally —
the signature database is a candidate generator, not proof; (18) a contract whose function shares the
`transfer` selector is not the token — read the log's emitting address.

## M-300 (OBSERVED) — standing watch at head 26,732,465

`findings/snapshots/watch-s56-20261229T0055Z/watch.txt` (raw eth_call output):

| item | value | vs baseline |
|---|---|---|
| head | 26,732,465 (`0x197e7b1`) | — |
| router EIP-1967 impl | `0xcc735caf5354415308dbd826e9734a70b69461d6` | SAME (post-upgrade impl) |
| `paused()` | reverts `IPOR_012` | SAME (swaps paused) |
| `AmmTreasuryEth.getLiquidityPoolBalance()` | 30.359435892680763596 stETH | — |
| ipstETH `totalSupply()` | 26.099860015917816652 | — |
| lens `getIpTokenExchangeRate(stETH)` | 1.163203016191087280 | — |
| `stETH.balanceOf(treasury)` | 0.025628328806696185 | — |

Balance-derived rate `GLPB·1e18 // supply` = 1,163,203,016,191,087,**279** vs lens 1,163,203,016,191,087,**280**
— a 1-wei half-up rounding difference, i.e. the head-era book is empty and `soap ≈ 0` (exit gap 0).
No anomaly; **no payable candidate; S28 verdict unchanged.**
