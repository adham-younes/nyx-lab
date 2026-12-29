# S93 — the exit-wall gap is a STATIC stock, not a decaying NAV term (M-331..M-335)

Tick s66 · 2026-12-29T04:2xZ · stage `post_window_readonly` · **READ-ONLY**
(`eth_blockNumber` / `eth_getBlockByNumber` / `eth_getLogs` / `eth_call` only — no transaction, no fork,
no gate operation, no grant action)

- Head this tick: **26,733,564** (`0x197ebfc`), ts 1798518203 — **2/2 providers agree** on number,
  timestamp and block hash (`findings/snapshots/bound-invariance-s66/head-pin.txt`).
- Standing watch (verbatim):

```
WATCH 0x197ebf6 | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0 emerg_not_owner=0
```

- Raw: `findings/snapshots/watch-s66-20261229T0422Z/` (watch),
  `findings/snapshots/bound-invariance-s66/{wall-probe-head26733565.txt,flow-6000.txt,head-pin.txt}`.
- Dependency note (fifth tick in a row): a fresh sandbox lacks pycryptodome, and the watch line comes out
  **EMPTY** without it — `python3 -m pip install pycryptodome` was run before the watch (rc=0), then all
  five sub-harnesses returned rc=0.

---

## M-331 (OBSERVED) — standing watch green, coverage byte-identical to s65

`env -u RPC -u NYX_RPC bash findings/harness/standing-watch.sh s66` → all six alarm terms **0**.
Details: **24 paused / 52 not-paused of 76** state-changing selectors, **0 DISAGREE**; **7 not present in
the impl compare set** (unchanged); **WIRING GREEN — every pointer matches the S2/S20 baseline**; 8/8
implementation slots SAME.

| pool | LP | float | AM | coverage | rate |
|---|---|---|---|---|---|
| stETH | 30.359399103604389250 | 0.025628328806696185 | 31.405541034173607272 | 1.035303× | 1.163201606640371226 |
| weETH | 0.486320372188819783 | 0.486320372188819783 | 0 | 1.000000× | 1.108586957762390199 |
| USDC | 92,618.353127 | 2,750.208094 | 90,576.784514 | 1.007651× | — |
| USDT | 17,055.303068 | 751.222950 | 17,202.666008 | 1.052687× | — |

- **OBSERVED:** USDC surplus `708.639481`, USDT surplus `898.585890` — identical to the wei to every pin
  since M-045 (26,704,531). Standing invariant (float + AM ≥ LP) holds on all four pools.
- **INFERRED:** no upgrade, no rewiring, no pause flip, no soap deviation in the 106 blocks since the s65
  watch. Nothing new evented on the in-scope surface.

---

## M-332 (OBSERVED, negative with positive control) — no vault transfer since the s65 scan; M-317 branch (a)
still not triggered

`python3 findings/harness/vault-flow-history.py 6000` (window `[26,727,569 … 26,733,569]`, 2,318 stETH
`Transfer` logs, 100-block chunks, 0 chunk failures, **positive control FOUND** — the known
26,729,954/26,730,004 pair):

| # | block | dir | amount (stETH) | counterparty |
|---|---|---|---|---|
| 1 | 26,729,954 | in | 1.005178214101420497 | `0xf9039d4f…f910c4` (S88 cycle) |
| 2 | 26,730,004 | out | 1.003678851179417242 | wstETH `0x7f39c581…5e2ca0` |
| 3 | 26,733,439 | out | 0.015284522422841016 | `0xc1032101…8f419ef2` (M-328 third-party redeem) |

- **OBSERVED:** the newest vault transfer is still the M-328 redeem at 26,733,439, i.e. **0 new vault
  transfers in the 130 blocks since the s65 scan ended** (26,733,472). The vault's idle is byte-identical
  to s65: `2,237,120,219,807,836,829` wei.
- **OBSERVED:** M-317's falsifier window `[26,733,168 … 26,737,154)` is still open and branch (a) is **not**
  triggered; branch (b) ("no transfer by ~26,740,000") is ~6,400 blocks away.
- **METHOD FLAG:** the probe's own line `observed rate = 6.15 vault-transfer events / 24 h` is computed
  from **3** events in 3,485 blocks. Per method rule 32 this is **not a rate** and is **not quoted** as
  one; it is printed here only to mark it as a small-sample artefact. M-327's 2.44 events/24 h (17 events,
  167 h) remains the engagement's number.

---

## M-333 (OBSERVED, the tick's decisive test) — with NAV and `maxWithdraw` both decaying and the vault
frozen, the **withdraw bound does not move by one wei**

`python3 findings/harness/vault-exit-wall-probe.py` (steps=80, S91/M-323 convergence rule in force), pin
26,733,565. This is a **zero-event window**, which is what makes the test decisive: over
`[26,733,445 … 26,733,565]` (120 blocks, 0 vault transfers, M-332) every quantity that could be NAV- or
fee-derived is expected to move, and one quantity is not.

| quantity | 26,733,445 | 26,733,565 | Δ over 120 blocks | per block |
|---|---|---|---|---|
| vault `totalAssets` | 1,975,991,779,549,125,671,202 | 1,975,991,506,609,620,005,584 | −272,939,505,665,618 | −2.274e12 |
| `maxWithdraw(treasury)` = `convertToAssets(shares)` | 31,405,545,085,345,546,714 | 31,405,540,747,364,974,391 | −4,337,980,572,323 | −3.615e10 |
| idle stETH in the vault | 2,237,120,219,807,836,829 | 2,237,120,219,807,836,829 | **0** | 0 |
| **largest OK `withdraw()`** (converged) | **2,261,824,454,870,887,824** | **2,261,824,454,870,887,824** | **0** | **0** |

- **OBSERVED:** `withdraw(2,261,824,454,870,887,824)` succeeds and `…825` is the first reverting amount at
  both ends of the span and at the s65 pin (26,733,479). `withdraw(31e18)` reverts
  `Error("BALANCE_EXCEEDED")` (bracket valid).
- **OBSERVED (sensor control):** Δ`totalAssets` / Δ`maxWithdraw` = **62.919** over the clean span, and
  vault `totalSupply`/`treasury shares` = 178,978,865,020,208,401,656,653 / 2,844,611,436,591,447,877,984 =
  **62.917**. The two agree to 3e-5, i.e. `maxWithdraw` is exactly the linear NAV (`shares·TA/TS`) sensor
  and it is behaving correctly — the non-movement of the bound is not a broken read.
- **OBSERVED:** the bound is byte-identical across **86 blocks** (26,733,479 → 26,733,565).
- **INFERRED (the falsifier fired against every NAV/fee explanation):** had the bound been a NAV- or
  fee-derived quantity it would have fallen by ~3.615e10 × 86 ≈ **3.1e12 wei** over those 86 blocks. It
  fell **0**. Therefore `bound = idle + K` with **K = 24,704,235,063,050,995 wei held as a static stock**,
  not a decaying residue.
- **INFERRED (consequence for M-329b):** the M-329b constraint — "a path that pays more stETH than the
  vault holds must obtain the difference from a real liquid source outside the vault address" — is now
  supported by a *quantitative non-decay test*, not only by the bound − balance inequality. A real liquid
  stETH reserve (or a static withdrawable limit backed by one) fits; unrealized-fee, rounding residue and
  NAV-derived virtual liquidity do not.
- **UNKNOWN (unchanged, and now bounded):** *which* address fronts K. Not decidable without the verified
  Fusion source; **non-payable either way** (root cause and actor are outside the 12 in-scope contracts;
  impact remains liveness on IPOR LPs). Per the brief this is not worth more calls this tick.

---

## M-333b (OBSERVED) — mechanism recital in force: the wall is a shared, third-party-drained buffer

- **(a) the pin:** 26,733,565. **(b) shared buffer:** the vault's stETH `totalSupply` is
  178,978,865,020,208,401,656,653 shares and IPOR's treasury holds 2,844,611,436,591,447,877,984
  (**1.589 %**), yet the treasury's `maxWithdraw` (31.40554 stETH) and `maxRedeem` (2,844.61 shares) are
  account-agnostic and its withdraw bound is 101.1 % of the vault's *entire* idle — so other holders'
  redeems remove IPOR's exit capacity 1:1 (measured M-328: 0.015284522422841016 stETH taken by
  `0xc1032101…8f419ef2` at 26,733,439). **(c) third-party movable at gas cost:** yes — M-328's redeem was
  an ERC-4337 UserOp through EntryPoint `0x5ff1…2789`, not an IPOR action.
- **OBSERVED:** max single `redeemFromAmmPoolStEth` at this pin = **1,944,481,886,853,324,697 ipstETH** =
  **7.450162 %** of the 26,099,860,015,917,816,652 supply (s65: 1,944,481,712,340,834,284 = 7.4502 %;
  the +1.7e-10 relative move is the rate ticking down 1.163201711e18 → 1.163201607e18, not a pool event).
- **OBSERVED:** weETH leg unchanged — `totalAssets 0`, `totalSupply 0`, `maxWithdraw 0`, `withdraw(1)`
  reverts `0x24a01144`. **No weETH wall.** Async exit still absent from the in-scope treasury
  (`requestRedeem`/`redeemFromRequest` → empty revert; `*AssetManagementInternal` → `IPOR_008`).

---

## M-334 (OBSERVED, METHOD) — a bracket whose `lo` was never proven OK reports a meaningless bound

The probe prints, for the weETH vault: `withdraw(1) from=treasury -> REVERT 0x24a01144` and then
`largest OK withdraw = 1`. The "bound" is simply the initial `lo` carried through the loop, because the
loop only lowers `H` and never re-validates `L`. The stETH bracket is unaffected (it prints
`withdraw(1) -> OK`), but the rule is binding for every future bracket:

> **41.** a bisection bound is only a bound if `lo` was proven non-reverting in the same block; print the
> `lo` verdict next to every reported bound, and never quote a "largest OK" whose `lo` reverted.

---

## M-335 (OBSERVED, third kill of "gap = fee") — same-block inequality at a new block

At 26,733,565 the gap is `24,704,235,063,050,995` wei and `getUnrealizedManagementFee()` is
`286,473,696,029,202` wei → factor **86.2** (s65: factor 274; S26: 1.6). Three pins, three different
factors, one of them *below* the gap and two above: the gap is not the unrealized fee. Combined with M-333
(the gap does not decay while the NAV does), the fee explanation is dead by two independent tests, not one.

---

## Verdict

**No payable candidate. S28 verdict unchanged.** This tick adds one measured constraint rather than a new
surface: the stETH exit wall's `bound − idle` term (**24,704,235,063,050,995 wei**) is a **static stock** —
byte-identical across an 86-block span in which the vault's NAV and `maxWithdraw` both decayed at
3.615e10 wei/block — so it cannot be the unrealized fee, a rounding residue, or NAV-derived virtual
liquidity, and must be liquid stETH held (or withdrawable) outside the vault address. The wall remains a
**shared, third-party-drained buffer** at **7.450162 %** of supply, movable by any vault holder at gas cost,
root-caused in an out-of-scope contract. Standing watch green; no in-scope surface unread; nothing to
submit.
