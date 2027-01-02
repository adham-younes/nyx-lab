# S162 — the narrowing-cast family, measured: ZERO silent truncations in 1,112 cast sites, and the protocol's own cap binds 7.9e10× before any `uint128` can overflow

tick s135 · 2027-01-02T03:2xZ (sandbox clock) · post-window **READ-ONLY** · Sourcify v2 verified
source (`runtimeMatch=match` on 13/13, `exact_match` on the two legacy treasuries) + `eth_call` at head
**26,761,858** (`0x1985a82`) · **no transaction, no fork, no gate call**

raw
- `findings/snapshots/s135-20270102T0322Z/coverage-matrix.txt` (per-tick surface census, first command)
- `findings/snapshots/s135-20270102T0322Z/narrowing-cast-census.txt` (NEW, 13 contracts, 1,112 sites)
- `findings/snapshots/s135-20270102T0322Z/uint-headroom.txt` (NEW, `eth_call` at head)
- `findings/snapshots/s135-20270102T0322Z/{standing-watch.log,param-watch.txt,fee-series.txt}` (alarm set)

harness new
- `findings/harness/narrowing-cast-census.py` — pulls Sourcify v2 `abi,compilation,sources` for the 13
  in-scope addresses, prints `runtimeMatch` per contract, then walks every source line for an
  integer-narrowing conversion (`.toUintN(` / raw `uintN(`), tagging each site with the enclosing function
  and whether that function is an external/public non-view entry point. Reproduces from the committed JSON
  cache (`findings/snapshots/.sourcify-cache/`) with **no RPC**.
- `findings/harness/uint-headroom.py [block]` — `getBalance()` / `getBalancesForOpenSwap()` on the four
  storages; decodes in **source order** (see §4, the trap) and prints `uint128_max − value` in units of the
  pool. Selectors computed by keccak, never typed.

```
python3 findings/harness/coverage-matrix.py
python3 findings/harness/narrowing-cast-census.py
RPC=https://eth.drpc.org python3 findings/harness/uint-headroom.py
```

## 0. Why this unit, and the class named before it was measured (rule 126)

`coverage-matrix.py` — whose only strong output is its negative side — returned **`never_named=0` of 339
ABI functions (`state_changing=177`)** across all 13 contracts: every entry point in scope has already been
named somewhere in the 3.6 MB corpus, so "a new surface" cannot be found by name any more. What a name does
not prove is what *kind* of arithmetic runs behind it.

**Class C-135 (named before measuring):** *every integer narrowing conversion in the executed code, and
whether any of them can lose value.* Four routes out of the property "a narrowing conversion never loses
value":
(i) **explicit SafeCast** (`value.toUintN()`) — reverts on overflow: lossless, but a monotone accumulator
can make its own writer revert forever (a freeze, not a theft);
(ii) **raw Solidity cast** (`uintN(value)`) — truncates **silently**, the loss-of-funds shape;
(iii) **implicit conversion on assignment** — a compile error for narrowing in 0.8.x, so it cannot exist in
verified source (it must also be ruled out in the *deployed* bytecode, which `dispatch-vs-abi` S106/M-383
already ties to this ABI on 12/12);
(iv) **assembly masking** (`and(x, 0xff…)`, `shr`) — invisible to a source grep; enumerated, not measured.

So the class spans deposit/withdraw (`addLiquidityInternal`, `subtractLiquidityInternal`), AM interaction
(`_updateStorageWhenInteractionWithAssetManagement`), swap open/close (`_updateSwapsWhenOpen`,
`_updateBalancesWhenCloseSwap*`), SOAP indicators, and the fee buckets — one cast family, shared by all four
pools because USDC/USDT share an implementation and stETH/weETH share one.

## 1. OBSERVED (M-588) — 1,112 narrowing sites, and **zero raw casts in any project file**

`narrowing-cast-census.py` over the 13 in-scope addresses. `runtimeMatch` is printed per contract so the
provenance is stated: `match` on 11, `exact_match` on `AmmTreasury legacy USDC` (matchId 5453203) and
`AmmTreasury legacy USDT` (19834964).

| contract (verified source) | files | narrowing sites | of which in a project file |
|---|---|---|---|
| IporProtocolRouterEthereum `0xcc73…61d6` | 43 | **0** | 0 |
| AmmtTreasuryBaseV2 stETH `0x30ae…153c` / weETH `0xb1c0…f0c0` | 37 | 93 each, **all inside OZ `SafeCast.sol`** | **0** |
| AmmTreasury legacy USDC `0x866d…eb49` / USDT `0xabcb…a82b` | 36 | **0** | 0 |
| AmmStorage legacy USDC `0x91c3…6ab1` / USDT `0x6228…3f2e` | 35 | 234 each (93 SafeCast.sol + 73 ABDKMathQuad + **68 AmmStorage.sol**) | **68** |
| AmmStorageBaseV1 weETH `0x4f4f…ef8c` / stETH `0x9525…a281` | 1 (flattened) | 229 | libraries inline |
| ipUSDC / ipUSDT / ipweETH / ipstETH | 1 each | **0** | 0 |
| **total** | | **1,112** | see below |

Direct count on the project source only (regex `(?<!\.)\bu?int(8|16|32|64|128|160|192|224|248)\s*\(`):

```
AmmStorage legacy USDC: own_files=22 assembly=9 unchecked_blocks=6 raw_casts=0 safecast_calls=68
AmmTreasuryBaseV2 stETH: own_files=18 assembly=13 unchecked_blocks=4 raw_casts=0 safecast_calls=0
AmmTreasury legacy USDC: own_files=18 assembly=9 unchecked_blocks=4 raw_casts=0 safecast_calls=0
```

- **`raw_casts = 0` in every project file of all three codebases.** Route (ii) — the only silent-loss route
  in source — does not occur. The 68 AmmStorage conversions are all `SafeCast.toUintN()` ⇒ revert-on-overflow.
- The four **ENTRY**-level sites (`external`/`public`, non-view) are all `toUint128` on an asset amount:
  `addLiquidityInternal:249` (`_balances.liquidityPool + assetAmount.toUint128()`),
  `subtractLiquidityInternal:256`, `updateStorageWhenTransferToCharlieTreasuryInternal:367`,
  `updateStorageWhenTransferToTreasuryInternal:379`. Identical in both AmmStorage generations.
- The remaining 64 are inner: AM interaction (`:443/:444`), open/close swap balances (`:490..:554`), the
  swap struct writer (`:579..:585`) and the SOAP indicators (`:657..:737`).
- Route (iv) is enumerated but **not measured**: `assembly` appears 9–13× per codebase, exclusively in the
  ERC-7201 diamond-slot getters (`StorageLib.sol:76..139`, `StorageLibBaseV1.sol:128..223`) and in
  `IporMath.rayPow` (`IporMath.sol:100`) — none of them narrow a value; `rayPow` is the canonical RAY power.
  Recorded as reviewed-by-reading, not as scanned.
- `unchecked` blocks (6 / 4 / 4): `AmmStorage.sol:236,477`, `PauseManager.sol:36,56`, `IporMath.sol:24,41`.
  `IporMath.divisionInt:24/41` wraps only `absX/absY`, `absX%absY` and `int256(divAbs)*(sign|1)`; read, not
  scanned. `unchecked` is a *different* failure mode (underflow wraps instead of reverting) and is **out of
  this class** — recorded so the next tick does not claim it was covered.

## 2. OBSERVED (M-589) — every revert-on-overflow destination has ≥ 2×10^15 pools of headroom, and the protocol's own cap binds 7.9e10× earlier

`uint-headroom.py` at head 26,761,858. Field order taken from the verified source (`AmmStorage.sol:128`,
`AmmStorageBaseV1.sol:5198`), not from the ABI (see §4).

| word (destination of a `toUintN`) | USDC `0xB3d1…4ba5` | USDT `0x364f…B1CE` | weETH `0x77Fe…e3b5` |
|---|---|---|---|
| `totalCollateralPayFixed` | 0 | 0 | 0 |
| `totalCollateralReceiveFixed` | 0 | 0 | 0 |
| `liquidityPool` | 91,357.971575726717683080 | 16,872.119761555879086551 | not exposed by `getBalance()` (BaseV1) |
| `vault` | 89,316.402963000000000000 | 17,019.482702000000000000 | — |
| `iporPublicationFee` / `treasury` / `totalLiquidationDepositBalance` | (legacy: separate getter) | — | 0 / 0 / 0 |
| `totalNotionalPayFixed` / `ReceiveFixed` | 0 / 0 | 0 / 0 | 0 / 0 |

- OBSERVED: every swap-side accumulator (`totalCollateral*`, `totalNotional*`) is **0** on all four
  storages — the books are empty, which independently re-confirms S23/M-071 (all `openSwap` entry points
  paused; "no swap has been opened for long enough that none is left open").
- OBSERVED headroom, in units of the pool itself: `uint128_max − 91,357.97e18` = **3.72 × 10^15 ×
  liquidityPool** (USDC) and **2.02 × 10^16 ×** (USDT); `uint128_max − vault` differs from the same bound by
  one pool (it is the same statement one term over).
- OBSERVED, and this is the number that decides the class: **`maxLiquidityPoolBalance` =
  4,294,967,295,000,000,000,000,000,000 = (2^32−1)·1e18**, i.e. **79,228,162,532.7× smaller than
  `uint128` max**. The cap that already returns `IPOR_304` on every over-cap deposit binds **7.9e10×**
  before any `toUint128` on a pool-sized quantity could revert. In units of today's USDC pool the cap is
  **47,012×** away, and `uint128` is 7.9e10× beyond the cap.

⇒ **INFERRED (class C-135 verdict):** routes (i)/(ii)/(iii) cannot lose value on this code. A `toUint128`
revert needs a pool 4.7e4× larger than today's *and* 7.9e10× past a cap that the deposit path enforces
first; a truncation needs a raw cast and there are none. The one live-adjacent residual is that
`maxLiquidityPoolBalance` is quoted per pool and is **not** a bound on `totalCollateral*`/`totalNotional*` —
but those are written only by the paused `openSwap` path and are 0. Recorded as HYPOTHESIS-free: the
distance is measured, not argued.

## 3. OBSERVED (M-590) — byproduct: two independent lenses on the LP balance now reconcile, to below the printed unit

The stored-word lens (`_balances.liquidityPool`, `_balances.vault`) and the watch's mark-to-market lens are
different quantities. Their difference is exactly the AM unrealised step:

| | stored `liquidityPool` | stored `vault` | watch `AM` = `maxWithdraw(treasury)` | AM − vault | stored LP + (AM − vault) | watch `LP` | residual |
|---|---|---|---|---|---|---|---|
| USDC | 91,357.971575726717683080 | 89,316.402963 | 90,604.488116 | 1,288.085153 | **92,646.056728726717683080** | 92,646.056729 | **−2.73e-7** |
| USDT | 16,872.119761555879086551 | 17,019.482702 | 17,205.321609 | 185.838907 | **17,057.958668555879086551** | 17,057.958669 | **−4.44e-7** |

The residuals are **below half of the last printed digit** of the watch's 6-dp asset formatting, so the
identity `LP_lens = liquidityPool_stored + (maxWithdraw − vault_stored)` holds at the lens's own resolution.
This is the first time the record has tied the stored words to the mark-to-market LP with an explicit
decomposition; it says the two lenses agree on the *booked* AM term and that the whole gap the record has
been calling "surplus" is the AM unrealised gain, not an accounting hole.
(INFERRED: for weETH the same identity is untestable — `getBalance()` (BaseV1) does not expose
`liquidityPool`, and the pool's AM leg is `0`; declared not-testable, not "zero".)

## 4. OBSERVED — instrument trap, and the rule it earns

The first draft of `uint-headroom.py` decoded `getBalance()` **positionally from the ABI order guess**
`(liquidityPool, tcPF, tcRF, vault)` and printed `liquidityPool = 0` for a pool that holds 91,357.97 USDC —
one field away from reporting an accounting hole that does not exist. The verified source
(`AmmStorage.sol:128`) writes `(totalCollateralPayFixed, totalCollateralReceiveFixed, liquidityPool, vault)`,
and `AmmStorageBaseV1.sol:5198` returns five fields of which `liquidityPool` is **not one** (it lives in
`getBalancesForOpenSwap()` there). The ABI carries no field names, so a positional guess is unfalsifiable
until it is checked against the writer.

Also re-confirmed: `0x95257efe…a281` is the stETH AmmStorage **implementation**, so calling it returns its
own empty storage (all zeros) — the known trap. It is labelled `IMPL` in the harness output and no number
from it is used.

## 5. Verdict

- **C-135 is CLOSED, negative, with numbers.** Zero raw narrowing casts in three codebases; 68 SafeCast
  conversions in the storage writer, 4 of them at ENTRY level, all on amounts already bounded by
  `maxLiquidityPoolBalance`, which binds 7.9e10× before `uint128`.
- **NOT PAYABLE.** Nothing here is a vulnerability; it is a class eliminated by measurement plus one
  cross-lens identity that removes "surplus" as a residual (S139/M-497 stands, now decomposed).
- Not measured, recorded as such: assembly (read, not scanned); `unchecked` underflow (out of class);
  the same census over the *out-of-scope* AM vault (deliberately excluded).
- Open items carried forward unchanged: the 2027-01-02T12:00:11Z rebase adjudication (brief §b), the
  authority probe due s136, and the three standing UNKNOWNs (11 inner flash-loan actions, venue selector,
  B-reachability).
