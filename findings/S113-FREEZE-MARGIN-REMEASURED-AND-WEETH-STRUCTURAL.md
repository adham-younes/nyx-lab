# S113 — tick s86: freeze margin RE-MEASURED 30k blocks after S32 (grew, not shrank); the weETH margin is structurally invariant, not pause-gated (M-403, M-404)

Pins: standing watch `26,741,000` (`0x1980908`), param `26,741,001`, fee `26,740,000` + head read,
fee-edge `26,741,000`, authority `26,741,001`, freeze margin `26,741,004`, weETH storage
`26,700,000 / 26,720,000 / 26,741,000`.

Raw: `findings/snapshots/watch-s86-20261230T0521Z/`,
`findings/snapshots/s86-20261230T0521Z/{param.raw,fee.raw,fee-edge.raw,authority.raw,freeze-margin.raw,weeth-bucket-words.raw}`.

Scope note: read-only `eth_call` / `eth_getStorageAt` / `eth_getCode` against the 12 in-scope
contracts. No transaction, no fork, no gate call. The grant `G-5c3e21e6a836` expired
2026-12-25T04:45Z; this tick is `post_window_readonly` work under `findings/RENEWAL-REQUEST.md`.

## 0. Per-tick baseline (OBSERVED, all green)

- `WATCH 0x1980908 | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0 emerg_not_owner=0`
  — 24 paused / 52 not-paused of 76 selectors, 0 DISAGREE, WIRING GREEN, coverage byte-identical to
  s65–s85 (stETH 1.035293x, weETH 1.000000x, USDC surplus 708.639481 / USDT 898.585890).
- `PARAM 0x1980909 | keys=75 drift=0 new=0`.
- fee at 26,740,000 = `10,831,954,427,582,520` (fourth identical read; plateau since 26,739,885);
  idle bit-identical `2,251,443,348,425,784,830`; bound `2,276,097,937,558,129,049` ⇒ no re-bisect.
- fee-edge: f* = `928,329,141,194,303,863` wad (92.832914 %), live fee 1.083195 % =
  **91.749719 pp below** ⇒ alarm not tripped. (f* moved 1.6e−8 vs s85 purely from the `mw` term:
  `mw` drifted 3.1e8 wei in 995 blocks; idle bit-identical.)
- authority probe: manager still 8,872 B with no EIP-1967 slots, `authority()` =
  `0xa3281cd6a4b7e4d324ba06be334861e867fa7238` (18,539 B), `getTargetFunctionRole(mgr,0xdaf635de)=902`,
  `canCall`/`hasRole(902,·)` = `[1,0]` for the setter EOA `0x6d3b…e6e6` **only**, all delays and the
  9-of-28 gated selector map unchanged from S112. **No membership drift ⇒ role-graph crawler not run.**

## 1. M-403 (OBSERVED) — the stETH freeze margin grew after 29,858 blocks; the mechanism re-proves on live bytecode

S32 measured the margin at 26,711,146 (96.5887 % of `float + maxWithdraw`). Re-measured at
26,741,004 with the same harness (`freeze-margin-mechanism-probe.py`, one call) and the same
stateDiff-override method:

| term | value at 26,741,004 |
|---|---|
| `float` = stETH.balanceOf(treasury) | `25,630,026,264,454,309` |
| AM shares / `maxWithdraw` / `convertToAssets` | `2,844,611,436,591,447,877,984` / `31,413,650,898,881,404,471` / same ⇒ **NAV − maxWithdraw = 0** |
| buckets (collatPF / collatRF / pubFee / treasury / liqDeposits) | 0 / 0 / `360,000,000,000,000,000` / `711,770,259,375,914,196` / 0 |
| `getLiquidityPoolBalance()` | `30,367,510,665,769,944,584` (recomputed by hand, `delta_vs_getter = 0`; the harness prints this as `30.367510665769945177` because it formats an int through a `float` — an 18-digit float artefact, not a second value) |
| **freeze margin** | **`30,367,510,665,769,944,584` wei = `30.367510665769944584` stETH = 96.59098 % of (float + maxWithdraw)** |

- vs S32 `30,346,541,134,995,899,114` (96.5887 %) ⇒ the margin **grew by `20,969,530,774,045,470` wei
  (0.020969530774045470 stETH)** while the pool grew too; the freezable share rose 0.0023 pp. **The margin is not
  eroding.** (INFERRED: margin grows with the AM leg's `maxWithdraw`, i.e. with Lido/Market yield,
  at a slightly faster rate than the buckets.)
- Mechanism re-proven on this pin: override `collatPF = lhs+1` ⇒ `getLiquidityPoolBalance()` reverts
  `SafeCast: value must be positive` **through the in-scope router**
  (`router.getIpTokenExchangeRate(stETH)` also reverts; `getAmmPoolsLensConfiguration(stETH)` reverts
  `IPOR_017`); override `collatPF = lhs−rhs` ⇒ returns **0 exactly**. Control (no override) returns
  `1,163,512,396,129,686,810`.
- Storage mapping re-confirmed, not assumed: packed word `(pubFee | treasury<<128)` found at **slot 203**
  of the stETH AmmStorage, collat word **slot 202**, sentinel override read back through
  `getBalance()` unchanged ⇒ layout claim stands at this pin.

## 2. M-404 (OBSERVED + INFERRED) — weETH's 100 %-of-float margin is **structurally** invariant, not pause-gated

At the same run, weETH reports a margin of **`486,320,372,188,819,783` = 100.0000 %** of
`float + maxWithdraw`, because every subtracted term is zero (all five buckets 0, `AM shares = 0`).
A 100 %-of-assets margin reads as "one wei of bucket is enough to freeze" — S32 refused the same
shape for stETH on *writer gating*. For weETH the gating is stronger and worth stating separately:

- **OBSERVED (router surface census, s86 pause snapshot):** the router exposes exactly **three**
  weETH selectors — `provideLiquidityWeEthToAmmPoolWeEth` `0xa1d8efe5`,
  `redeemFromAmmPoolWeEth` `0x8f8f7783`, `rebalanceBetweenAmmTreasuryAndAssetManagementWeEth`
  `0x6454aef2` (all `paused=0 call=0`). **There is no weETH `openSwap*`/`closeSwap*` selector at
  all** (the 24 swap selectors that exist cover stETH/USDC/USDT/DAI only).
- **INFERRED (source):** `collatPF`, `collatRF` and `liqDeposits` are written only by the
  open/close-swap paths; `iporPublicationFee` and `treasuryBucket` are *credited* only by those same
  paths (the `transferToTreasury`/`transferToCharlieTreasury` paths of M-387 only **decrement** them).
  Provide/redeem/rebalance touch none of the five words.
- **OBSERVED (corroboration, `weeth-bucket-word-watch.py`, 3 pins spanning 41,000 blocks):** storage
  words `190..220` of the weETH AmmStorage are **all zero** at 26,700,000 / 26,720,000 / 26,741,000
  (`31/31` words each; the window brackets the stETH build's measured pair 202/203, and the check is
  "all zero", so it holds for any layout inside the window).

⇒ **weETH freeze reachability is invariant, not conditional**: it does not depend on the 24 paused
swap selectors staying paused (a pause can be flipped by the pauser) nor on the AM leg's health — no
callable path in the deployed router can create a subtracted term for weETH. This is a *stronger*
statement than S32 made for stETH and it removes a "what if the pause is lifted" branch from the
engagement's DoS surface.

Positive control that the stETH gating is *weaker* (still refuted but conditional): this pin the
24 swap selectors read `paused=1 call=1 AGREE` on all four swap assets, and the stETH margin equals
96.5910 % of assets — the S32 conclusion therefore needs the pause census to hold, which the standing
watch checks every tick; the weETH conclusion needs nothing but the router's own selector set.

## 3. Verdict

OBSERVED: the freeze mechanism is a real circuit breaker on live bytecode, the stETH margin is
30.367511 stETH (96.5910 %) and **rising**, and weETH's margin is 100 % of its float with **no
callable writer**.
INFERRED: no actor — privileged or not — can drive either pool's `getLiquidityPoolBalance()` negative
with the deployed router; the freeze is liveness-conservative and the weETH branch is unreachable by
construction.
**NOT PAYABLE. S28 verdict stands.** No new surface is opened by this measurement; it closes the
last conditional wording around the freeze class (the S32 margin is now dated twice, 29,858 blocks
apart, with the direction measured).

## 4. Method rules (binding, extends the set)

- **(85) an "archive RPC" verdict is per-method, not per-provider** — `eth_getStorageAt` at
  block 26.70M is served by drpc but now returns **HTTP 403** from `ethereum-rpc.publicnode.com`
  (and drpc rejects *batched* JSON-RPC with 403 while single calls pass). Probe the method you need,
  call-by-call, before concluding "no archive" (extends rule 82; rule 84 = the s85 addendum's "an unfinished sweep is UNKNOWN, never a partial graph").
- **(86) "margin == 100 % of assets" is not automatically the safer reading** — it is safe only if
  the subtracted terms have **no writer**. Prove writer absence **structurally** (router selector
  census + the writers' call graph), not by a pause flag: a pause can be flipped by an EOA, an absent
  selector cannot be called (extends rule 83 "resolve to the holder's type" into "resolve a gate to
  its *kind*: flag vs absence").

## 5. Reproduce

```
env -u RPC -u NYX_RPC bash findings/harness/standing-watch.sh s86
RPC=https://eth.drpc.org python3 findings/harness/param-watch.py
RPC=https://eth.drpc.org python3 findings/harness/fee-update-watch.py
RPC=https://eth.drpc.org python3 findings/harness/fee-edge-threshold.py 26741000
RPC=https://eth.drpc.org python3 findings/harness/withdraw-manager-authority.py 26741001
RPC=https://eth.drpc.org python3 findings/harness/freeze-margin-mechanism-probe.py 26741004
RPC=https://eth.drpc.org PINS=26700000,26720000,26741000 python3 findings/harness/weeth-bucket-word-watch.py
grep -ci weeth findings/snapshots/watch-s86-*/pause.txt   # 6 lines, 3 unique selectors, no swap selector
```
