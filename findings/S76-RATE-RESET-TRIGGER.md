# S76 — THE RATE-IDENTITY "RESET" IS A SWAP CLOSE (`closeSwapsStEth`), not a mint/burn and not the Lido rebase

Tick 2026-12-28T04:20Z · stage `post_window_readonly` · **READ-ONLY**
(`eth_call` / `eth_getLogs` / `eth_getBlockByNumber` / `eth_getTransactionReceipt` /
`eth_blockNumber` only; no transaction, no fork, no gate op, no grant action) ·
head pin **26,726,444** (`eth_blockNumber` on `drpc`; the earlier tick-head arithmetic
"26,730,501" was a mental-arithmetic error — `0x197d005` = 26,726,405, so head was
consistent across providers, no anomaly this tick).

Work item (procedure rank a): close the one residual UNKNOWN S75/M-256 named — **the
trigger that snaps `supply·rate/1e18 − GLPB` back to identity** between the sawtooth
teeth. New harness **`findings/harness/era-reset-tx.py`** (full-block tx + receipt-log
inspector). Raw: `findings/snapshots/era-reset-20261228T0420Z/`.

---

## M-259 (OBSERVED) — the reset at 24,598,197 is one transaction, a `closeSwapsStEth`

The 70-pin profile (M-256) sampled every 7,200 blocks, so it located the reset only to
±7,200. Re-profiling at step 240 → step 10 → step 1 pinned the discontinuity to **block
24,598,197**:

```
block 24,598,196  GLPB 207052.668714268918228   gap −96,435,048,308,402,068
block 24,598,197  GLPB 206946.591135537886093   gap −80 wei            <- RESET
block 24,598,198  GLPB 206946.590898335195453   gap −3
```

Block 24,598,197 (683 txs) contains exactly one tx touching an in-scope stETH object:

```
tx 0xcd629d3f27cdd1090b1e8dc012b5b56e6e127cc5f23b0ea88a01c708baccc1ed
from 0x907ae230e3e6c15831ab52db1abb684bd2b5c49f  to ROUTER 0x16d1…26fd  value 0
selector 0x8adc2cfd = batchExecutor(bytes[])   (S31 mapping)
  └ inner 0x9606f781  == closeSwapsStEth(address,uint256[],uint256[],
                        ((uint256,uint256,uint256,int256,uint256,uint256,uint256,bytes) x2))
```

**Selector proof (OBSERVED):** `keccak256("closeSwapsStEth(address,uint256[],uint256[],((uint256,uint256,uint256,int256,uint256,uint256,uint256,bytes),(uint256,uint256,uint256,int256,uint256,uint256,uint256,bytes)))")[:4] = 0x9606f781` — exact match, not a guess. The inner calldata decodes to `beneficiary=0x907ae230…`,
`payFixedSwapIds=[]`, `receiveFixedSwapIds=[169]` (0xa9), and a signed
`CloseSwapRiskIndicatorsInput` (65-byte sig, expiry 1772797667).

The receipt emits (log index 9, address = ROUTER) an event whose topic0 `0xce32d7dd…`
matches **`CloseSwap(uint256,address,uint256,address,uint256,uint256)`** (computed,
MATCH) with `swapId=169` (indexed), `asset=stETH`, `timestamp=1772797451`,
`account=0x907ae230…`, `amount=1896435599709112634` (1.8964356 stETH),
`fee=1000000000000000` (0.001 stETH).

**What the tx does to the pool (OBSERVED, `steth-rate-third-term.py 24598196 24598197`):**

| field | 24,598,196 (before) | 24,598,197 (after) |
|---|---|---|
| storage collatRF | `1.8e18` | `0` |
| `getBalancesForOpenSwap()` | `(0, 0, 1.8e18, 1800e18)` | `(0, 0, 0, 0)` |
| treasury float stETH | `18987838389726155` | `197503024195626838` |
| AM `maxWithdraw` | `209875.149765392092569` | `207789.557000855159751` (−2,085.5928) |
| `treasury.getLiquidityPoolBalance()` | `207052.668714268918228` | `206946.591135537886093` (−106.0776) |
| `supply·rate/1e18` | `206956.233665960516160` | `206946.591135537886013` |
| **gap** | **−96,435,048,308,402,068** | **−80 wei (identity)** |

**OBSERVED:** the reset block is the block in which the last live open stETH swap
(swapId 169, a receive-fixed leg: `collatRF=1.8`, `notional=1800`) is **closed**. The
close releases the collateral bucket (`collatRF 1.8 → 0`), settles the AM leg
(`maxWithdraw −2,085.6`), and the rate snaps to the new `GLPB` to within ~80 wei.

## M-260 (OBSERVED) — every gap discontinuity in the sampled sawtooth is a `CloseSwap`

Enumerating `CloseSwap` (topic0 `0xce32d7dd…`) emitted by the router over two windows
(tenderly, 1,500-block pages): **24,590,000–24,599,999** and **24,810,000–24,859,999**
return exactly **4** closes, and **all 4 are gap-discontinuity blocks**:

| close block | swapId | gap before | gap after | Δgap (wad) | GLPB Δ (stETH) |
|---|---|---|---|---|---|
| 24,598,197 | 169 | −96,435,048,308,402,068 | −80 wei | **+9.6435e16** | −106.0776 |
| 24,820,225 | 170 | +100,130,067,134,419,310 | +40,176,341,060,056,188 | **−5.9954e16** | +59.9540 |
| 24,848,437 | 171 | +51,189,671,755,427,019 | +29,534,690,200,532,226 | **−2.1655e16** | +21.6552 |
| 24,848,568 | 172 | +29,566,447,568,569,703 | −89 wei | **−2.9566e16** | +29.5665 |

**OBSERVED:** each close steps the gap by a discrete amount; two snap to identity
(169, 172) and two step part-way (170, 171). The step equals the GLPB move caused by the
close (collateral released into / settled out of the pool) to within the ordinary
per-block drift, e.g. at 24,820,225 `Δgap = −5.9954e16` and `ΔGLPB = +5.9540e16` with the
rate numerator `N` carried (`ΔN ≈ 0`).

**INFERRED (closes the M-256 UNKNOWN):** the sawtooth's reset/inflection is driven by
**swap closes** — `closeSwapsStEth` transactions that change the GLPB collateral / AM
terms — not by liquidity mint/burn (M-255 already showed trades carry the gap) and not by
the daily Lido rebase (GLPB shows no daily +step). Between closes the gap drifts at
±(0.5–7)e8 wad/block (M-256); at a close it jumps by the size of the collateral/AM change.

**Residual (still UNKNOWN, but narrower):** the exact rule linking the rate numerator `N`
to `GLPB` across a close is not identical in the two cases — at 24,598,197 both `N` and
`GLPB` fall (~−9.6 / −106 stETH), while at 24,820,225 `N` is carried and only `GLPB`
moves. The *location* of the discontinuity is now named (the close); the *formula* that
decides whether `N` follows `GLPB` at a given close remains open.

## M-261 (OBSERVED) — payability unchanged: the peak gap is still fee-absorbed

The largest positive gap observed across these closes is **+1.0013e17 wad = 0.0486 % of
LP** (block 24,820,224, immediately before swap 170 closed). A full-supply exit at that
instant would pay `0.995 × N`, which is still `< GLPB` because the 0.5 % redeem fee is
~10× the gap. **INFERRED:** the reset mechanism does not create a payable path — a
redeemer cannot time a close (closes are executed by swap owners / keepers, and
`openSwap*` is pause-blocked `IPOR_012` with signer-gated `RiskIndicatorsInputs`), and the
fee absorbs the bounded deviation. S28 verdict unchanged.

## M-262 (OBSERVED) — standing watch @26,726,444: no drift on any falsification trigger

`NYX_RPC=https://eth.drpc.org python3 findings/harness/upgrade-watch-pin.py 26726444`:

- 8/8 EIP-1967 impl slots **SAME** (router `0xcc735caf…61d6`, treasEth `0x30ae182c…153c`,
  treasWeEth `0xb1c0ccb1…f0c0`, treasUsdc `0x866d6c95…eb49`, treasUsdt `0xabcb3ad4…a82b`,
  storUsdc `0x91c35e8e…6ab1`, storUsdt `0x622827f7…3f2e`, storWeEth `0x4f4f1613…ef8c`).
- 4/4 ipToken runtime keccaks **== S30/S53/S71 baseline** (ipUSDC `0xd0b52fed…5d6cfb` 4,412 B ·
  ipUSDT `0x3d745ef0…beaa3db` 4,412 B · ipweETH `0x4c10088b…7bd9098` 5,577 B ·
  ipstETH `0x882e759c…794b0f9a` 4,027 B). ipstETH supply `26.099860015917816652`
  = M-233/M-215 value ⇒ no stETH mint/burn since.
- `router.paused()` → `IPOR_012`; reentrancy slot = 1.
- four-lane coverage stETH 1.035309 / weETH 1.000000 / USDC 1.007652 / USDT 1.052689 (all ≥ 1);
  stETH AM `maxWithdraw == convertToAssets` (NAV gap 0);
  end-to-end redeem max `1.960362792015075683 ipstETH` = 7.511 % of LP (third-party Fusion
  vault ⇒ not payable).

## Method notes (binding)

1. **A block-sampled profile localises a discontinuity only to ±step.** The 7,200-block
   profile put the reset in a 7,200-block bucket; the actual write was found by stepping
   240 → 10 → 1 and then reading that one block. Do not attribute a "reset" to a sampled
   pin's block without step-1 confirmation.
2. **Name a selector by computing it, not by proximity.** `0x9606f781` was matched to
   `closeSwapsStEth` by recomputing the canonical tuple selector (MATCH), and the event
   `0xce32d7dd…` to `CloseSwap(uint256,address,uint256,address,uint256,uint256)` the same
   way. The interface's 5 pools-service selectors did **not** contain it — the close
   service is a separate branch of the router mapping (S13).
3. **A 0.05 %-of-LP sawtooth under a 0.5 % fee is not a finding.** Structure the drift,
   bound it, and compare to the fee; do not promote a bounded deviation to a vuln.

## Verdict

M-256's reset trigger is **`closeSwapsStEth`** (swap close), proven at four blocks with
matching `CloseSwap` events and measured gap steps. **No insolvency, no over-payout path,
not payable.** S28 verdict unchanged. Execution stays paused (post-window); renewal is
operator-held (`findings/RENEWAL-REQUEST.md`); the agent never issues/edits/extends a grant.
