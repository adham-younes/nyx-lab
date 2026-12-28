# S75 — THE "THIRD TERM" IN THE 24.4M–24.8M stETH RATE: a measured sawtooth, not a mystery

Tick 2026-12-28T04:00Z–05:10Z · stage `post_window_readonly` · **READ-ONLY**
(`eth_call` / `eth_getLogs` / `eth_blockNumber` only; no transaction, no fork, no gate op,
no grant action) · head pin **26,726,332** = `0x197cfbc`, 3/3 providers agree (`drpc` =
`publicnode` = `tenderly`) at 04:05Z.

Work item (procedure rank a): close the one UNKNOWN S74/M-250 left open — the term that sits
between the previously published position and the current one:
`supply·rate/1e18 − treasury.getLiquidityPoolBalance() = +54.1313 stETH` at 24,726,190.
Harnesses: **new** `findings/harness/steth-rate-third-term.py` (candidate decomposition) and
**new** `findings/harness/steth-gap-profile.py` (gap-vs-block profile). Raw:
`findings/snapshots/third-term-20261228T0400Z/` (`third-term-24726190.txt`, `at-trade-blocks.txt`,
`gap-profile-24426190-70x7200.txt`, `watch-26726332.txt`, `exit-gap-20x7200.{txt,json}`).

---

## M-253 (OBSERVED) — the era state: live open swaps, and `getAccruedBalance()` is absent there too

At block 24,726,190 (`third-term-24726190.txt`):

```
stETH AmmStorage 0x08a8Ec03…97c6  getBalancesForOpenSwap()
  = [450000000000000000, 450000000000000000000, 800000000000000000, 400000000000000000000]
  i.e. (collatPayFixed 0.45, notional 450, collatReceiveFixed 0.8, notional 400)   stETH
stETH AmmStorage  getBalance() = 5 words
  [450000000000000000, 800000000000000000, 360000000000000000, 711770259375914196, 3000000000000000]
treasury.getBalance() = empty revert (selector not on AmmTreasuryBaseV2 of that era)
getAccruedBalance() on the STORAGE and on the TREASURY = REVERT, data 0x  (empty return)
float(stETH @ treasury) = 682141667380364076 (0.6821)   AM.maxWithdraw = 205338221777529338165
```

**OBSERVED:** that pin is **not** the head-era configuration — two open swaps are live
(0.45 / 450 and 0.8 / 400 stETH) where all four lanes report `(0,0,0,0)` today (M-237); the
AmmLib `getAccruedBalance()` view is **absent** (empty revert) on both the storage and the
treasury at that era, reproducing the S32 quirk at a historical pin rather than only at head.
Consequence: the era's rate cannot be reconstructed from the `AmmLib.getAccruedBalance` model
— it has to be measured.

## M-254 (OBSERVED) — the rate numerator is NOT `GLPB`; it accrues upward every block while `GLPB` decays

Twelve adjacent pins spanning 24,725,990 → 24,726,300 (supply constant at
183,647,439,105,612,988,562 the whole time — no mint/burn in that range, see M-255):

| block | supply | N = supply·rate/1e18 | GLPB | N − GLPB |
|---|---|---|---|---|
| 24,725,990 | 183,647.439105612988562 | 203,749.676757203267447 | 203,695.640535842294941 | +54,036,221,360,972,506 |
| 24,726,190 | 183,647.439105612988562 | 203,749.724497785947381 | 203,695.593185533788045 | +54,131,312,252,159,336 |
| 24,726,300 | 183,647.439105612988562 | 203,749.750842533239173 | 203,695.567400712323894 | +54,183,441,820,915,279 |

**OBSERVED:** over those 310 blocks `supply` is **byte-identical**, `rate` **rises
monotonically** (relative ~1.17e-12 per block) and `GLPB` **falls monotonically**
(relative ~1.16e-12 per block) — opposite signs, nearly equal magnitudes, so the gap
`N − GLPB` grows at **+4.75e11 wad/block**. A stored constant rate cannot rise every block,
and a live balance-derived numerator cannot rise while the balance falls ⇒ **the era's
mint/redeem rate is an independently accruing quantity**, not `treasury.getLiquidityPoolBalance()`.
This is the concrete content of the "third term": an accrual channel, sign-positive in this
stretch, of order 1e-12 relative per block (≈ 3e-6 /year — dust, not staking yield).

## M-255 (OBSERVED) — trades do not recompute it: the divergence is continuous across mint/burn

`eth_getLogs` (ipstETH `Transfer`, zero-address legs) over 24,700,000–24,840,000 on
`rpc.mevblocker.io`, 10,000-block windows (`at-trade-blocks.txt`):

```
24,702,432 MINT 0.001944110   24,721,662 BURN 0.179169221   24,743,740 MINT 0.199570678
24,749,160 BURN 0.199570678   24,752,908 MINT 0.002357615   24,776,159 MINT 0.316818084
```

| block | supply | GLPB | N − GLPB |
|---|---|---|---|
| 24,721,661 | 183,826.608326167181763 | 203,938.446540814523538 | +52,004,813,660,743,032 |
| 24,721,662 (BURN 0.179169221) | 183,647.439105612988562 | 203,740.618219921812863 | +52,005,284,731,696,584 |
| 24,743,739 | 183,647.439105612988562 | 203,892.238429757309647 | +62,665,178,687,061,319 |
| 24,743,740 (MINT 0.199570678) | 183,847.009783763995264 | 204,113.877106471065559 | +62,665,658,439,341,480 |

**OBSERVED:** at each trade `supply` and `GLPB` step together — the 24,721,662 burn removed
197.828 stETH of assets for 179.169 ipstETH, i.e. 198.821 gross at rate 1.109695, i.e. exactly
the 0.5 % fee (S63/M-199) — and the divergence moves by only **+4.71e11 wad**, its ordinary
per-block drift. So a provide/redeem neither resets nor recomputes the divergence; the rate is
carried through the trade.

## M-256 (OBSERVED) — 70-pin profile: the divergence is a sawtooth that returns to ≈0 at resets

`python3 findings/harness/steth-gap-profile.py 24426190 7200 70` (≈ 20 days, 504,000 blocks):

```
1st quarter (24,426,190 → 24,591,790):  gap drifts NEGATIVE, ~ -7e8 wad/block, to -1.004e17
24,598,990:  gap = -11      <- RESET to identity
24,620,590 → 24,814,990:                gap drifts POSITIVE, ~ +4.9e8 wad/block, to +9.7522e16
24,822,190:  gap = +4.098e16 (-5.65e16 step)   <- partial reset
24,850,990:  gap = +46      <- RESET to identity
24,894,190:  gap = -39 ; later pins sit at -8..-92 wei (identity-level)
```

**OBSERVED:** (a) at three pins the divergence is **within a few tens of wei of zero**
(24,598,990 = −11, 24,850,990 = +46, 24,653,890 ≈ −19) — the identity is *exact* there, which
is why M-244's 80/80 (sampled every 7,200 blocks at head) sees equality; (b) between resets it
drifts **monotonically** at ±(0.5–7)e8 wad/block; (c) peak observed divergence **+9.75e16 wad =
0.048 % of LP** (positive ⇒ the rate would pay *more* than `GLPB`); (d) the reset points do not
coincide with the six mints/burns in M-255, and their spacing is irregular (24.60M → 24.85M =
250,000 blocks, then 24.85M → 24.89M = 43,200) ⇒ the reset trigger is **UNKNOWN** (an accrual /
index write path, not a trade and not the daily Lido rebase — `GLPB` shows no daily +step).

**INFERRED (payability):** the sawtooth is bounded by **0.048 % of LP** while the redeem path
charges **0.5 %** — a full-supply exit at a peak-gap pin pays `0.995 × N < GLPB`, so the fee
absorbs it with a ~10× margin. Consistent with S70/M-230 (arithmetic) and S74/M-252 (the 14 era
"violations" are this same two-sided drift). **No insolvency, no over-payout path, not payable.**

## M-257 (OBSERVED) — standing watch at 26,726,332: all five falsification triggers clear

`NYX_RPC=https://eth.drpc.org python3 findings/harness/upgrade-watch-pin.py 26726332`

- 8/8 EIP-1967 impl slots **SAME** (router `0xcc735caf…61d6`, treasEth `0x30ae182c…153c`,
  treasWeEth `0xb1c0ccb1…f0c0`, treasUsdc `0x866d6c95…eb49`, treasUsdt `0xabcb3ad4…a82b`,
  storUsdc `0x91c35e8e…6ab1`, storUsdt `0x622827f7…3f2e`, storWeEth `0x4f4f1613…ef8c`).
- 4/4 ipToken runtime keccaks **== S30/S53/S71 baseline** (ipUSDC `0xd0b52fed…5d6cfb` 4,412 B ·
  ipUSDT `0x3d745ef0…beaa3db` 4,412 B · ipweETH `0x4c10088b…7bd9098` 5,577 B ·
  ipstETH `0x882e759c…794b0f9a` 4,027 B).
- `openSwap*` still paused (router `paused()` → `IPOR_012`), reentrancy slot = 1,
  four-lane coverage 1.0353 / 1.0000 / 1.0077 / 1.0527 ≥ 1, `maxWithdraw == convertToAssets`
  (NAV gap 0), stETH exit wall unchanged (`end-to-end redeem max 1.960362195968627929 ipstETH`
  = 7.511 % of LP, third-party Fusion vault ⇒ not payable).
- No new allowance surface is introduced by anything measured this tick (allowance matrix not
  re-run; the token code hashes are unchanged, so M-205's matrix still describes it).

## M-258 (OBSERVED) — 20-pin exit-gap sweep ending at head: 0 violations in 80 lane-trials

`NYX_RPC=https://eth.drpc.org NYX_DUMP=… python3 findings/harness/exit-gap-sweep.py 26726332 7200 20`

0 violations / 80 (pool,pin) trials. Worst gaps vs the `supply/2e18+1` bound: stETH −9/14,
weETH 0/1, USDC −33,145/35,099, USDT −6,111/6,420. Flow detector: stETH/USDC/USDT 20 distinct
`(supply,lp)` pairs (positive control — the probe can see a moving lane), **weETH 1** ⇒ zero
weETH flow again (extends M-223/M-228/M-236/M-245), so the M-228 boundary test was **not**
re-run (its trigger condition did not occur).

---

## Verdict

**OBSERVED:** the S74/M-250 "third term" is no longer an unmeasured mystery: in the
24.4M–24.8M era the ipToken mint/redeem rate is an **independently accruing** quantity that
(a) rises every block while `GLPB` falls, (b) is carried unchanged through mints/burns,
(c) drifts monotonically between resets at ±(0.5–7)e8 wad/block, (d) returns to the identity
within tens of wei at irregular reset pins, and (e) is bounded by 0.048 % of LP — 10× below the
0.5 % redeem fee. The *cause* of the reset remains **UNKNOWN** and changes no current claim.
Standing watch and the 20-pin trigger-3 sweep are both clean at 26,726,332.

**S28 VERDICT UNCHANGED: no payable candidate.** Execution stays paused (post-window);
renewal is operator-held (`findings/RENEWAL-REQUEST.md`); the agent never issues/edits/extends
a grant.

## Method notes (reusable)

1. **A zero-result log query is not evidence of absence — positive-control the filter.** The
   first pass of M-255 returned "0 mint/burn events in 50,000 blocks" because the zero-address
   filter compared a 40-hex-char decoded topic against a 32-byte (`0x` + 64 zeros) constant:
   the comparison could never be true. Fixed to `0x` + 40 zeros, the same windows returned six
   events. A filter that cannot match looks exactly like a quiet pool.
2. **Distinguish "the identity is false" from "the identity is a different definition."**
   Sample adjacent blocks before concluding: a numerator that moves in the *opposite* direction
   from the balance it is supposed to equal cannot be that balance, whatever the single-pin
   delta says.
3. **A relation that looks like an invariant at 7,200-block sampling can be a sawtooth.** The
   reset pins are the only blocks where the era identity is exact; a per-pin test must report
   the pin's distance from the last reset, or it measures sampling, not solvency.
4. Transcript addresses in `getLogs` topics decode as `0x` + 40 hex chars; contract constants
   are 32-byte words. State both sides in the same width, or add a control event you know exists.
