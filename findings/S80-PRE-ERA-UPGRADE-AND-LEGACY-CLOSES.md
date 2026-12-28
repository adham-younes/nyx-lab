# S80 — the pre-23.88M "unreadable" span is an **implementation upgrade**, and it contains **156 in-scope stETH closes**

Tick `s53` · 2026-12-28T05:40Z sandbox clock · stage `post_window_readonly` · **READ-ONLY**
(`eth_call` / `eth_getLogs` / `eth_getTransactionByHash` / `eth_getTransactionReceipt` / `eth_getCode` /
`eth_getStorageAt` / `eth_blockNumber` only; no transaction, no fork, no gate op, no grant action).
Head at start **26,726,803** (`0x197d193`, three providers agree); head during the census **26,726,814**
(`0x197d19e`); head at the watch pin **26,726,814**.

Work item (procedure rank b, then a): S79's "Not proven / still open" named the last unenumerated span —
*"pre-23.88M closes remain unenumerated; if that window is ever scanned, the same two-column table
(book at b−1/b, identity band at b) is the test."* This tick scanned it. The scan did not just add rows:
it showed that the S74/M-248 boundary at 23,876,361 is an **implementation upgrade of the in-scope
proxies**, not the birth of the stETH AMM, and that **156 stETH closes exist below it on the same in-scope
router/storage/treasury**.

New harness `findings/harness/pre-era-close-census.py` (modes: range scan, `--census-batched`,
`--state-pins`, `--lane`). Raw: `findings/snapshots/pre-era-close-20261228T0540Z/`,
`findings/snapshots/watch-20261228T0540Z/`.

Commands (verbatim):

```bash
# router birth (binary search over eth_getCode)
#   -> first code block 18,307,251 (last empty 18,307,250)

# 1) range scan with the two-column table, 23,800,000..23,966,778
NYX_RPC=https://eth.drpc.org NYX_LOGS=https://rpc.mevblocker.io \
  python3 findings/harness/pre-era-close-census.py 23800000 23966778

# 2) full-life batched census of every router CloseSwap, 18,307,251..23,799,999
NYX_RPC=https://eth.drpc.org NYX_LOGS=https://rpc.mevblocker.io \
  python3 findings/harness/pre-era-close-census.py --census-batched 18307251 23799999

# 3) era boundary: proxy code, EIP-1967 impl slots, lens readability, 10 pins
#    findings/snapshots/pre-era-close-20261228T0540Z/era-boundary-impl-slots.txt

# 4) state rule out of sample in the pre-first-close span
NYX_RPC=https://eth.drpc.org python3 findings/harness/pre-era-close-census.py \
  --state-pins 23880000 23966000 10000

# 5) standing watch
NYX_RPC=https://eth.drpc.org python3 findings/harness/exit-gap-sweep.py 26726814 7200 20
NYX_RPC=https://ethereum-rpc.publicnode.com python3 findings/harness/upgrade-watch-pin.py 26726814
```

---

## M-279 (OBSERVED) — 156 `closeSwapsStEth` closes exist **below** the S74 boundary, from block 18,838,568

Full-life census of `eth_getLogs(address=ROUTER, topic0=CloseSwap)` over **18,307,251–23,799,999**
(550 windows of 10k, 5 windows per POST; first run: `logs=331`, `failed_windows=35` in 7 chunks):

| inner selector | pool | count |
|---|---|---|
| `closeSwapsStEth` | stETH | **156** |
| `closeSwapsUsdc` | USDC | 69 |
| `closeSwapsUsdt` | USDT | 69 |
| `closeSwapsDai` | DAI | 31 |
| `0x1b3fbad4` | unclassified (legacy close entry point) | 12 |
| `0xf41ee124` | unclassified | 5 |
| `0x6d19dd64` | unclassified | 4 |
| `0xa9059cbb` (ERC-20 `transfer`) | close nested inside a non-close tx | 1 |
| `0x6a761202` (Safe `execTransaction`) | close nested inside a Safe tx | 1 |

Counts sum above the 331 log rows because several txs close two swaps in one `batchExecutor`.
**Caveat (binding for this table):** only `batchExecutor` is unwrapped, so a close nested inside a Safe
transaction (`0x6a761202`) or inside an arbitrary call (`0xa9059cbb`) is **unclassified**, and the 21 rows
under the three unknown selectors are *not yet attributed to a pool* — the legacy router era used a
different close entry point. **156 is therefore a LOWER BOUND** for legacy stETH closes.

Retry run with per-window fallback (`full-life-census-retry.txt`) was still hitting HTTP 504 on several 50k
chunks when this tick closed, so the residual is **unresolved**, not zero: the tally above stays a lower bound
and the exact count is queued for s54.

Boundary rows: first legacy stETH close **18,838,568**, last **23,782,123**; the scan of
23,800,000–23,966,778 returns exactly 3 logs (`closeSwapsUsdc` 23,840,865 / 23,846,121, `closeSwapsUsdt`
23,846,130) and **zero stETH**; the first stETH close of the current era is 23,966,779 (swap 166, S79).

## M-280 (OBSERVED) — the 23,876,361 boundary is an **implementation upgrade**, not the AMM's birth

The three in-scope stETH proxies (`0x16d1…26fd` router, `0x6339…eE4E` treasury, `0x08a8…97c6` storage)
all have code (177 B proxies) at every pin back to 18,838,568. What changes at 23,876,361 is the
implementation set:

| pin | router impl | treasury impl | storage impl | `getIpTokenExchangeRate(stETH)` |
|---|---|---|---|---|
| 18,838,568 | `0x1c26abf0` | `0xa19b16a4` | `0x95257efe` | revert `IPOR_017` |
| 20,000,000 | `0x47f13dad` | `0xa19b16a4` | `0x95257efe` | revert `IPOR_017` |
| 22,000,000 | `0xc1754849` | `0xa19b16a4` | `0x95257efe` | revert `IPOR_017` |
| 23,000,000 / 23,500,000 / 23,782,000 / 23,800,000 | `0xc1754849` | `0xa19b16a4` | `0x95257efe` | revert `IPOR_017` |
| **23,876,360** | `0xc1754849` | `0xa19b16a4` | `0x95257efe` | revert `IPOR_017` |
| **23,876,361** | **`0xcc735caf`** | **`0x30ae182c`** | `0x95257efe` | **1.086010475553977821e18** |
| 26,726,814 | `0xcc735caf` | `0x30ae182c` | `0x95257efe` | 1.163006807967388982e18 |

`getAmmGovernancePoolConfiguration(stETH)` answers in **both** eras and returns the **same** asset
(`0xae7a…fE84`), ipToken (`0xc404…1F0C`), storage (`0x08a8…97c6`) and treasury (`0x6339…eE4E`); the only
difference is word 4, `0` at 23,800,000 → `0xb8a451107a9f87fde481d4d686247d6e43ed715e` at 23,876,361
(the address the watch pin calls "stETH AM vault"), while the word holding `0x75dc10597861b687ea1c6f955cdda0c913e2299f`
is unchanged. So the legacy closes ran **on the in-scope proxies**, through a predecessor implementation set,
and the lens cannot price that era (`IPOR_017`) — the cause of the lens revert is **UNKNOWN** (the pool
config exists, so it is not "pool not found"; the `0` in word 4 is a candidate, unproven).

**INFERRED:** S74/M-248's "stETH and weETH lanes are first readable at 23,876,361" is a true *measurement*
but its scope note ("era claims about those lanes are undefined below that block") should read: **the lens
is undefined below the upgrade**, while the AMM, its book and its closes are not.

## M-281 (OBSERVED) — the legacy era's state is readable: same 4-word book, and `GLPB` answers

| pin | `getBalancesForOpenSwap()` (collatPF, notionalPF, collatRF, notionalRF) | `getLiquidityPoolBalance()` | ipstETH supply |
|---|---|---|---|
| 18,838,568 | `(10.718067, 5224.0336, 17.601465, 8800.7325)` | 1,869.485867212579298577 | 1,852.67 |
| 23,000,000 | `(0, 0, 0.6, 480)` | 265.662145277302566262 | 247.325 |
| 23,782,000 | `(0, 0, 1.9446869338505466, 1944.6869338505467)` | 225.514937055999475065 | 207.666 |

The book getter returns the **same 4 words in the same order** as at head, on the **same storage proxy**
(impl unchanged `0x95257efe`), so the S79 `R-book` predictor is computable for every legacy close.
At 18,838,568 the book carries **14,024 stETH of notional against a 1,869 stETH pool** — 7.5× the current
era's entire book, on a pool 8× smaller.

Rate getters that **revert** at these pins: `getAccruedBalance()`, `getExchangeRate()`,
`getCurrentExchangeRate()`, `getIpTokenExchangeRate()` (storage and treasury), and all of the above on the
legacy AMM proxy `0x75dc1059…2299f` (171 B proxy; every selector reverts `0x`). **`N` is not yet
obtainable for the legacy era ⇒ the identity band cannot be computed there yet.**

## M-282 (OBSERVED) — the M-276 state rule extends out of sample to 23,880,000–23,966,000

Nine arbitrary pins (step 10k, no close at any; the first stETH close is 23,966,779):

| pin | book | gap = GLPB − N (wad) | band |
|---|---|---|---|
| 23,880,000 | `(0,0,1.48187,1154.72)` | −15,069,139,610,343,707 | STALE |
| 23,890,000 | same | −13,461,304,060,041,042 | STALE |
| 23,900,000 | same | −12,602,257,126,487,402 | STALE |
| 23,910,000 | same | −10,297,234,572,600,749 | STALE |
| 23,920,000 | same | −8,136,202,100,962,341 | STALE |
| 23,930,000 | same | −9,036,813,222,712,525 | STALE |
| 23,940,000 | same | −7,083,295,219,136,847 | STALE |
| 23,950,000 | same | +648,494,236,727,616 | STALE |
| 23,960,000 | same | +4,843,902,896,396,803 | STALE |

All 9 have a **live** book and all 9 are STALE; |gap| spans **6.48e14 … 1.51e16**. This corrects the
*shape* of M-276's claim: "live book ⇒ |gap| ∈ [3.88e16, 4.39e16]" was a 4-pin artefact — the live-book
band is **[6.5e14, 4.4e16]**, still **12 orders above** the empty-book band (≤ 95 wei). The separation
survives; the upper bound does not. Note also that the gap here is mostly **negative** (rate stale *high*,
i.e. `N > GLPB`) in a state where the book is live — the opposite sign from the 24.5M–24.85M live pins.

## M-283 (OBSERVED) — standing watch at head 26,726,814

`exit-gap-sweep.py 26726814 7200 20` ⇒ **0 violations / 80 lane-trials**; worst per lane stETH −10/14,
weETH 0/1, USDC −34,523/35,099, USDT −5,933/6,420. `upgrade-watch-pin.py 26726814` ⇒ **8/8 impl slots SAME**
(router `0xcc735caf`, treasEth `0x30ae182c`, treasWeEth `0xb1c0ccb1`, treasUsdc `0x866d6c95`,
treasUsdt `0xabcb3ad4`, storUsdc `0x91c35e8e`, storUsdt `0x622827f7`, storWeEth `0x4f4f1613`), ipToken
keccaks `ipUSDC 0xd0b52fed…`, `ipUSDT 0x3d745ef0…`, `ipweETH 0x4c10088b…`, `ipstETH 0x882e759c…` (**all four == S30/S36 baseline**),
`router.paused()` `IPOR_012`, reentrancy slot 1, coverage 1.035309 / 1.000000 / 1.007652 / 1.052689,
stETH exit wall 1.960363388061523437 ipstETH = 7.511 % of LP (third-party vault ⇒ not payable),
weETH flow detector 1 distinct (supply,lp) pair ⇒ M-228 boundary test still not re-run.

---

## Payability

**Unchanged: no payable candidate.** Nothing measured this tick moves the 214 ppm worst over-claim
(S79/M-278) or the 5,000 ppm fee. The new material is *surface*, not a finding: 156 in-scope stETH closes
with a book 7.5× larger than the current era, whose identity band is **not yet computable** because the
legacy-era rate source is missing. Until `N` is recovered for that era, no claim about legacy-era
deviation (payable or not) can be made — and per the s52 method rule, an unmeasurable band is **UNKNOWN**,
not evidence either way.

## Next (s54), in order

1. **Recover the legacy-era rate numerator.** Dump `eth_getStorageAt` slots 0–48 of the storage proxy
   `0x08a8…97c6` at two adjacent legacy pins (e.g. 23,000,000 and 23,000,001) and find the slot whose value
   moves by drift scale (~1e10–1e12 wad/block, S77/M-254) while supply is constant; cross-check the
   recovered rate against `GLPB/supply` at an **empty-book** legacy pin (identity must hold to ≤ 100 wei).
   Positive control: the same slot must reproduce the head-era lens rate at a head pin.
2. With `N` recovered, run the two-column test (book at `b−1`/`b`, identity band at `b`) over the **156**
   legacy closes — a 22× larger out-of-sample sample than S79's 7, in an era whose book is 7.5× larger.
3. Attribute the 21 unknown-selector rows (`0x1b3fbad4`, `0xf41ee124`, `0x6d19dd64`) — resolve via
   4byte/selector computation for the legacy close ABI, and unwrap Safe `execTransaction` for the
   `0x6a761202` row.
4. Do **not** re-open: close-write rule (answered s52), approval class, ledger census, rebase-vs-flow,
   head-era rounding/lens, legacy bucket-vs-lens, identities, freeze class, close-driven exit gap.

## Method rules added

5. **A lens revert is not an era boundary.** Before declaring a lane "undefined" below a block, read the
   EIP-1967 impl slots of the in-scope proxies at that block — an upgrade reproduces a hard boundary
   exactly, and the state underneath (book, `GLPB`, supply) usually stays readable.
6. **Bound a census by the router's birth block, not by convenience.** Binary-search `eth_getCode` for the
   router's first block (18,307,251) before claiming a "full-life" population.
7. **Batch-of-5 `eth_getLogs` fails on long ranges**: mevblocker returns HTTP 504 for some 50k-block chunks;
   the harness now retries the failing chunk per-window and reports the residual failure count. A census
   with `failed_windows > 0` is a lower bound and must be labelled as such.
