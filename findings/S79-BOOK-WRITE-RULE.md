# S79 — the close-write rule FOUND: `N` is re-derived exactly when the stETH open-swap book empties

Tick `s52` · 2026-12-28T05:26Z sandbox clock · stage `post_window_readonly` · **READ-ONLY**
(`eth_call` / `eth_getLogs` / `eth_getTransactionByHash` / `eth_getBlockByNumber` / `eth_blockNumber`
only; no transaction, no fork, no gate op, no grant action) · head **26,726,702** (`0x197d12e`,
hash `0x2a418f1b0e491b01e132d387c44798deed36a37620c8498694a06053d0a7d4fa`, ts `1,798,435,295` =
2026-12-28T05:21:35Z; `eth.drpc.org` and `ethereum-rpc.publicnode.com` agree).

Work item (procedure rank a): S78/M-272.1 left the open UNKNOWN *"`getBalancesForOpenSwap()` empty-reverts
at all 13 close pins, so `R-book` is untestable"* — contradicting S77/M-253's successful read at
24,726,190. This tick (1) resolves that contradiction, (2) **fixes a sampling defect in the 13-close
sample** that invalidates part of S77/S78's population, and (3) with a correct sample the rule
**holds 7/7 at close events and 10/10 on arbitrary state pins**. New harnesses
`findings/harness/book-write-rule.py` and `findings/harness/close-pool-classify.py`.
Raw: `findings/snapshots/book-rule-20261228T0522Z/`.

Conventions (unchanged from S77/S78): `N = ipstETH.totalSupply() * router.getIpTokenExchangeRate(stETH) / 1e18`,
`GLPB = AmmTreasuryEth.getLiquidityPoolBalance()`. **This file uses `gap = GLPB − N`** (S78 used `N − GLPB`;
the sign is flipped, magnitudes identical). Payable ⇔ `N > GLPB` by more than the 5,000 ppm redeem fee,
i.e. `−gap / N > 0.005`. Identity band: the lens is `half_up(GLPB·1e18/supply)`, so a balance-derived rate
leaves `|gap| ≤ supply/(2·1e18) + 1` (≈ 90–100 wei here); a stale rate leaves 1e15–1e17.

Commands (verbatim):

```bash
# routine standing watch (20 pins, step 7,200 = one Lido rebase) + impl/keccak/pause/coverage pin
NYX_RPC=https://eth.drpc.org python3 findings/harness/exit-gap-sweep.py 26726702 7200 20
NYX_RPC=https://ethereum-rpc.publicnode.com python3 findings/harness/upgrade-watch-pin.py 26726702

# M-273  book getter target test (storage vs treasury, 4 pins)
python3 findings/harness/book-write-rule.py --control        # NYX_RPC=https://eth.drpc.org

# M-274  pool classification of the 13 CloseSwap events (calldata selector, batch unwrapped)
NYX_RPC=https://eth.drpc.org NYX_LOGS=https://rpc.mevblocker.io \
  python3 findings/harness/close-pool-classify.py

# M-275/M-276  close-event rule + state-level rule
#   findings/snapshots/book-rule-20261228T0522Z/{book-rule,close-pool-classify,state-vs-book,steth-closes-gap}.txt
```

---

## M-273 (OBSERVED) — M-272.1 is a **target error**, not a state difference: the book lives on the AmmStorage

`getBalancesForOpenSwap()` = `0x6c2c986e`, called at four pins on two addresses:

| pin | `0x08a8Ec03…97c6` (AmmStorageEthProxy) | `0x63395EDA…eE4E` (AmmTreasuryEthProxy) |
|---|---|---|
| 24,598,196 | `(0, 0, 1.8e18, 1800e18)` | revert `0x` |
| 24,598,197 | `(0, 0, 0, 0)` | revert `0x` |
| 24,726,190 | `(0.45e18, 450e18, 0.8e18, 400e18)` | revert `0x` |
| 26,726,702 | `(0, 0, 0, 0)` | revert `0x` |

The treasury reverts **including at head**, where no state question exists ⇒ the selector is simply not on
that contract. S78/M-272.1's "the book is not readable at these pins" is **withdrawn**: the book is readable
at every pin, from the storage, and the 24,726,190 value reproduces S77/M-253 exactly.
**INFERRED:** `R-book` was never untestable — the harness had been pointed at the wrong proxy.

## M-274 (OBSERVED) — 6 of the "13 stETH closes" are **not stETH closes**: the sample was pool-contaminated

`CloseSwap(uint256,address,uint256,address,uint256,uint256)` = `0xce32d7dd…f01a0` is emitted by the router
for **every** AMM, so `address=ROUTER, topic0=CloseSwap` is pool-agnostic. Each close tx is
`batchExecutor(bytes[])` (`0x8adc2cfd`); unwrapping the batch gives the real entry point:

| block | swap | inner selector | pool |
|---|---|---|---|
| 23,966,779 | 166 | `0x9606f781` | **closeSwapsStEth** |
| 24,066,887 | 167 | `0x9606f781` | **closeSwapsStEth** |
| 24,066,893 | 1375 | `0xa5450264` | closeSwapsUsdc |
| 24,067,059 | 168 | `0x9606f781` | **closeSwapsStEth** |
| 24,167,252 | 461 | `0xef04a40e` | closeSwapsUsdt |
| 24,178,163 | 1376 + 462 | `0xa5450264` + `0xef04a40e` | closeSwapsUsdc **+** closeSwapsUsdt (one tx, two closes) |
| 24,276,406 | 1377 | `0xa5450264` | closeSwapsUsdc |
| 24,439,473 | 1378 | `0xa5450264` | closeSwapsUsdc |
| 24,448,850 | 463 | `0xef04a40e` | closeSwapsUsdt |
| 24,598,197 | 169 | `0x9606f781` | **closeSwapsStEth** |
| 24,820,225 | 170 | `0x9606f781` | **closeSwapsStEth** |
| 24,848,437 | 171 | `0x9606f781` | **closeSwapsStEth** |
| 24,848,568 | 172 | `0x9606f781` | **closeSwapsStEth** |

Selector proofs recomputed, not guessed: `keccak256("closeSwapsStEth(address,uint256[],uint256[],((uint256,uint256,uint256,int256,uint256,uint256,uint256,bytes),(uint256,uint256,uint256,int256,uint256,uint256,uint256,bytes)))")[:4] = 0x9606f781`;
the same tuple shape gives `0xa5450264` = Usdc, `0xef04a40e` = Usdt, `0x00afa614` = WeEth, `0xd0aa46b1` = Dai.

**INFERRED (correction):** the correct stETH population is **7 closes** — 166, 167, 168, 169, 170, 171, 172 —
not 13. Every S77/S78 statement that scored a *stETH rate* rule over "13 closes" mixes in 6 closes of other
pools. The 6 exclusions are consistent with the data they were measured against (a USDC/USDT close cannot
move the stETH rate, so those rows could only ever read "carried"), and M-268/M-269's conclusion ("every
simple rule refuted") is an artifact of that contamination for the book-based rule specifically.

## M-275 (OBSERVED) — with the pool-corrected sample, `R-book-after` holds **7/7**

`gap = GLPB − N` at `b−1` and `b`, plus the book (collatPF, notionalPF, collatRF, notionalRF) at both pins:

| close | swap | book(b−1) | book(b) | gap(b−1) | gap(b) | band(b) |
|---|---|---|---|---|---|---|
| 23,966,779 | 166 | `(0,0,1.4819,1154.72)` | `(0,0,1.1819,854.72)` | +6,915,769,243,442,659 | **+26,667,953,497,565,445** | STALE |
| 24,066,887 | 167 | `(0,0,1.1819,854.72)` | `(0,0,0.6543,327.14)` | +54,903,838,561,460,617 | **+12,682,311,954,320,072** | STALE |
| 24,067,059 | 168 | `(0,0,0.6543,327.14)` | `(0,0,0,0)` | +12,696,632,577,164,236 | **−10** | TIGHT |
| 24,598,197 | 169 | `(0,0,1.8,1800)` | `(0,0,0,0)` | +96,435,048,308,402,068 | **+80** | TIGHT |
| 24,820,225 | 170 | `(0.45,450,0.8,400)` | `(0.45,450,0,0)` | −100,130,067,134,419,310 | **−40,176,341,060,056,188** | STALE |
| 24,848,437 | 171 | `(0.45,450,0,0)` | `(0.25,250,0,0)` | −51,189,671,755,427,019 | **−29,534,690,200,532,226** | STALE |
| 24,848,568 | 172 | `(0.25,250,0,0)` | `(0,0,0,0)` | −29,566,447,568,569,703 | **+89** | TIGHT |

- `R-book-after` — **write ⇔ book(b) == (0,0,0,0)**: 3/3 writes fire, 4/4 non-writes do not ⇒ **HOLDS 7/7**.
- `R-book-before` — write ⇔ book(b−1) == (0,0,0,0): **REFUTED, 0/3** (no write ever starts from an empty book).
- Over the uncorrected 13-close sample the same rule scores 10/13 with 3 "false positives" — all three
  (`461`, `1376+462`, `1377`) are USDC/USDT closes at blocks where the *stETH* book happened to be empty.

**INFERRED (answers the S77/M-265 residual):** the stETH rate numerator is **re-derived from `GLPB` at the
close that empties the stETH open-swap book**, and is **carried (accruing) while any stETH swap is open**.
This is consistent with every prior observation that looked like an exception: at 169 the write is large
(−0.0096 stETH) because the AM leg settled out; at 168 and 172 the "write" is a small nudge because the
stale gap itself was small — the *event* is the same, only the magnitude differs. It also explains why
S77's "book empty ⇒ write" test failed on 172 when scored by ΔN: at 172 the book empties and `N` moves to
the balance, but `GLPB` had *already* arrived on the carried numerator, so ΔN stayed at drift scale while
the gap collapsed to +89. **ΔN is the wrong observable for a rate write; the identity band is the right one
(S78 method rule 1) and the book is the right predictor (this tick).**

## M-276 (OBSERVED) — the rule is a **state** property, not a close-event property: 10/10 separation

Ten arbitrary pins (no close at any of them), book + `N` + `GLPB`:

| pin | book | \|gap\| (wad) | band |
|---|---|---|---|
| 24,070,000 | EMPTY | 34 | TIGHT |
| 24,100,000 | EMPTY | 95 | TIGHT |
| 24,200,000 | EMPTY | 39 | TIGHT |
| 24,300,000 | EMPTY | 82 | TIGHT |
| 24,500,000 | `(0,0,1.8,1800)` LIVE | 38,843,402,610,370,278 | STALE |
| 24,700,000 | `(0.45,450,0.8,400)` LIVE | 42,083,973,884,072,222 | STALE |
| 24,830,000 | `(0.45,450,0,0)` LIVE | 43,875,020,232,549,855 | STALE |
| 24,900,000 | EMPTY | 6 | TIGHT |
| 26,000,000 | EMPTY | 7 | TIGHT |
| 26,726,702 | EMPTY | 4 | TIGHT |

Empty book ⇒ `|gap| ≤ 95` wei (6/6); live book ⇒ `|gap| ∈ [3.88e16, 4.39e16]` (4/4). No overlap by 14
orders of magnitude ⇒ **the open-swap book is the deciding condition**, and the "third term" of S74/M-250
and the "sawtooth" of S75/M-256 are the same fact viewed from two sides (the rate accrues while a swap is
open; it snaps to the balance when the book empties).

## M-277 (OBSERVED, record defect) — S78's head pin was mis-converted in decimal; the dormant count is 1,878,133

S78's brief line reads "head 26,727,629 (`0x197d0cd`)" — but `0x197d0cd = 26,726,605` (−1,024), and its
third window `24,900,000–26,727,700` therefore **over-ran the head by ~1,095 blocks** (that excess returns
no logs by construction, so the "zero closes" conclusion is unaffected). Corrected dormant span at this
tick's pin: `26,726,702 − 24,848,569 = 1,878,133` blocks (S78 stated 1,879,131). Same failure mode as s49's
`0x197d005` slip. **Rule:** every head pin must be recorded as `decimal = int(hex, 16)` from the same
response, never by hand.

## M-278 (OBSERVED) — payability unchanged; the corrected sample lowers the worst over-claim to 214 ppm

`−gap` is the over-claim direction (`N > GLPB`):

| pin | −gap (wad) | −gap / N |
|---|---|---|
| 24,700,000 | 42,083,973,884,072,222 | **206.5 ppm** |
| 24,830,000 | 43,875,020,232,549,855 | **214.2 ppm** |
| 24,820,225 (close 170) | 40,176,341,060,056,188 | 196.2 ppm |
| 24,848,437 (close 171) | 29,534,690,200,532,226 | 144.2 ppm |

Against the 5,000 ppm (0.5 %) redeem fee that is a 23× margin, and the direction of the rule is
unfavourable to an attacker: the rate is *stale low* relative to the balance while swaps are open, and it
snaps to the balance (gap → ~0) the moment they close, so the largest deviation coincides with the state in
which a swap liability is outstanding (collateral 0.25–1.8 stETH against a 183–204 k stETH pool).
**No payable candidate; S28 verdict unchanged.**

---

## Method rules added (binding)

1. **A `CloseSwap` log is pool-agnostic.** The router emits one topic for every AMM; attribute a close to a
   pool by unwrapping `batchExecutor` and reading the inner selector, never by the event alone. Any sample
   built from `address=ROUTER, topic0=CloseSwap` must be classified before it is used for a per-pool claim.
2. **Test a getter on the contract that owns the state.** `getBalancesForOpenSwap()` is an AmmStorage view;
   an empty revert from the treasury is not evidence about the book, and "selector reverts" must be checked
   against a pin where the answer is known (here: head, plus S77's 24,726,190 read).
3. **Prefer the state predicate to the event predicate.** "N is written at a close" is only a shadow of
   "N tracks GLPB while the book is empty"; sampling arbitrary pins separates the mechanism from the event
   and gives a 14-order-of-magnitude margin instead of a 7-row table.
4. **Record `int(hex,16)`.** Two head pins in two ticks were hand-converted ~1,000 blocks high.

## Not proven / still open

- Whether the write is *caused* by the emptying or merely co-timed with the settlement that empties it is
  **INFERRED**, not proven: no in-scope entry point lets a third party close a swap (`openSwap*` paused
  `IPOR_012`, closes signer-gated, S8/S23), so the causal test cannot be run read-only.
- No stETH close exists after 24,848,568 (S78/M-267), so the rule has 7 events of support, all in
  23.96M–24.85M. Pre-23.88M closes remain unenumerated; if that window is ever scanned, the same two-column
  table (book at `b−1`/`b`, identity band at `b`) is the test.
- Payability is unaffected in every direction measured (214 ppm vs 5,000 ppm).
