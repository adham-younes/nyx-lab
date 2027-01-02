# S163 — Class C-136: every `unchecked` block in the 13 deployed implementations, and the
one arithmetic site proven non-wrapping over its whole input domain

Tick s136 · 2027-01-02T03:4xZ · stage `post_window_readonly` · read-only
(Sourcify v2 metadata + `eth_call`; no transaction, no fork, no gate operation).

S162/M-588 closed Class C-135 and recorded the `unchecked` blocks as **out of class and not
covered** ("a different failure mode"). This tick names that remainder as its own class, measures
it, and closes it. Numbers first, proofs second.

---

## 1. Class C-136, named before measuring

A 0.8.x `unchecked { ... }` block removes the compiler's underflow/overflow trap for every
operation inside it. Four disjoint routes out of the property:

| route | shape | sink that makes it a bug |
|---|---|---|
| (i) `LOOP_COUNTER` | block only bumps a loop index bounded by an array length | none (needs O(2^256) iterations) |
| (ii) `UNDERFLOW` | `a - b` with no `require(a >= b)` before it | a store/transfer of ~2^256 |
| (iii) `OVERFLOW` | `a + b` / `a * b` that wraps | a small or sign-flipped value |
| (iv) `CAST_IN_BLOCK` | `uintN(x)` / `intN(x)` inside the block | a truncated amount |

The class is closed only when every block is assigned a route **and** every non-(i) block is
either guarded or shown non-wrapping over its whole input domain.

## 2. OBSERVED — census (instrument: `findings/harness/unchecked-block-census.py`)

```
python3 findings/harness/unchecked-block-census.py        # Sourcify v2 + cache, no RPC
```
Provenance is printed per contract: `runtimeMatch=match` on all 13 implementations.
De-duplicated on `(declaring library/contract, function, body hash)`, third-party declarations
inlined into the flattened files (`ABDKMathQuad`, `SafeCast`, `SafeERC20*`, `ERC20*`, `Address*`,
`StorageSlot*`, `Context*`, `Initializable`, `Ownable*`, `UUPS*`, `ERC1967*`) are counted
separately and never summed with IPOR's own.

**11 unique IPOR-authored `unchecked` blocks** across 13 implementations:

| declaring code | function | route | implementations |
|---|---|---|---|
| `PauseManager` | `addPauseGuardians` L36 | LOOP_COUNTER | 7 |
| `PauseManager` | `removePauseGuardians` L56 | LOOP_COUNTER | 7 |
| `AmmStorage` (legacy) | `getSwapIds` L236 | LOOP_COUNTER | 2 |
| `AmmStorage` (legacy) | `_getPositions` L477 | LOOP_COUNTER | 2 |
| `AmmStorageBaseV1` | `getSwapIds` L5329 | LOOP_COUNTER | 2 |
| `AmmStorageBaseV1` | `_getPositions` L5484 | LOOP_COUNTER | 2 |
| `AccessControl` (router) | `pause` L85 | LOOP_COUNTER | 1 |
| `AccessControl` (router) | `unpause` L97 | LOOP_COUNTER | 1 |
| `IporProtocolRouterAbstract` | `batchExecutor` L46 | LOOP_COUNTER | 1 |
| **`IporMath`** | **`divisionInt` L24** | `absX / absY; absX % absY;` | 8 |
| **`IporMath`** | **`divisionInt` L41** | `z = int256(divAbs) * (sign \| 1);` | 8 (CAST_IN_BLOCK + OVERFLOW) |

Nine of eleven are loop-index bumps whose body is exactly `++i;` — inert.

Third-party blocks (inlined, not IPOR-authored): **66 unique blocks** in `ABDKMathQuad`
(128-bit quad float, 29 uncheckeds in the flat copy), `SafeCast`, `SafeERC20*`, `ERC20*` — all
read, none re-audited here; they are the well-known upstream code and are named, not silently
dropped. **2 comment-only occurrences** of the word `unchecked` (OZ `SafeCast` docstring) are
excluded — the first draft counted one of them as a site inside `IporMath.rayPow`, a false
positive produced by an upward declaration scan crossing a `/** */` boundary (rule 200).

## 3. OBSERVED — the only arithmetic site in IPOR-authored code, and its proof

`IporMath.divisionInt(int256 x, int256 y)` (verified source, `match`):

```solidity
13|  uint256 absX = uint256(x < 0 ? -x : x);        // CHECKED negation
14|  uint256 absY = uint256(y < 0 ? -y : y);        // CHECKED negation
19|  int256 sign = (x ^ y) >> 255;
24|  unchecked { divAbs = absX / absY; remainder = absX % absY; }
31|  if (remainder << 1 >  absY) ++divAbs;          // sign < 0
35|  if (remainder << 1 >= absY) ++divAbs;          // sign >= 0
41|  unchecked { z = int256(divAbs) * (sign | 1); }
```

**Proof that L41 cannot wrap, over the entire input domain (not merely the reachable one):**

1. `unchecked` does **not** disable the division-by-zero trap: `absY == 0` panics at L24.
   So at L41, `absY >= 1`.
2. `x == type(int256).min` reverts at L13 (`-x` is checked in 0.8.x), so `absX <= 2^255 − 1`.
3. Therefore `divAbs = absX / absY <= 2^255 − 1 = type(int256).max`: the cast `int256(divAbs)`
   is value-preserving for every input.
4. `(sign | 1)` is `+1` when `x ^ y >= 0` and `−1` otherwise, so the product lies in
   `[−(2^255−1), 2^255−1]` — no wrap, both signs.

The single caller narrows this further: `InterestRates.sol:38`
(`addContinuousCompoundInterestUsingRatePeriodMultiplicationInt`) passes
`y = Constants.YEAR_IN_SECONDS` (31,536,000), so in practice `divAbs <= (2^255−1)/3.1536e7`.
Every other caller of `division*` in both codebases uses the **unsigned** `IporMath.division`
(no `unchecked` in it at all): `AmmStorage.sol:96,100`, `SoapIndicatorLogic.sol:25,41`,
`SoapIndicatorRebalanceLogic.sol:138,171`, `InterestRates.sol:20`.

**Verdict (OBSERVED): 0 unguarded, wrap-capable arithmetic operations in `unchecked` blocks in
IPOR-authored code, in all 13 deployed implementations.** Class C-136 closes negative.

## 4. OBSERVED — two adjacent rounding-direction facts on the same path (recorded, not candidates)

1. `divisionInt` rounds the **positive** tie away from zero (L35, `>=`) and the **negative** tie
   toward zero (L31, `>`). Reachable only on the exact tie `remainder << 1 == absY`.
   INFERRED bound: the result moves by exactly 1 wad unit of the rate (1e-18 relative), once,
   on a measure-zero input — dust, and it does not compound or repeat against a fixed reserve.
2. `InterestRates._toQuadruplePrecisionInt` (L86-95) nudges the input `+1` when
   `number % decimals > 0`, and **only for positive numbers** (`-1 % 1e18 == -1`, not `> 0`).
   The docstring states the intent ("during calculation this value is lost in the conversion").
   INFERRED: the asymmetry applies the 1-ulp nudge to a positive rate and not to a negative one,
   so it can only move a positive exponent up — i.e. it is in the direction that makes a
   pay-fixed payer owe *more*, never less. Bound: `<= 1e-18` relative on the exponent.

Neither is a finding: the direction of (2) is adverse to the actor who would exploit it, and the
magnitude of (1) is one wad unit on an exact tie.

## 5. OBSERVED — `rayPow` is assembly, not `unchecked`, and carries its own mul guard

`IporMath.rayPow` (BaseV1 copy, L511+) is a `assembly` block (S162 recorded it as read, not
scanned). It does **not** rely on the compiler for the multiply:

```
537|  let xx := mul(x, x)
538|  if iszero(eq(div(xx, x), x)) { revert(0, 0) }
```

An explicit mul-overflow check, the standard pattern. Recorded so the next reader does not have
to re-open the assembly to answer "is the pow guarded".

## 6. OBSERVED — per-tick alarm set (rule 102; `Crypto`/`requests` absent at container start
for the **20th** consecutive tick, installed 4.8.1 / 2.34.2 first)

- `bash findings/harness/standing-watch.sh s136` at `0x1985ad6` (**26,761,942**):
  `WATCH 0x1985ad6 | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0
  emerg_not_owner=0`, five sub-probes `rc=0`, pause **24 paused / 52 not-paused of 76**,
  `WIRING GREEN`, stETH `float = 0.025635320984763933` **bit-identical to s129..s135**
  ⇒ no rebase since 26,757,377; surplus USDC `708.639481` / USDT `898.585890` unchanged.
- `RPC=https://eth.drpc.org python3 findings/harness/param-watch.py` at `0x1985ad6`:
  `keys=75 drift=1 new=0` — the drift is the **already-recorded s130 fee move** (rule 180),
  printed as `getWithdrawFee: 9271774321361920 -> 7368655560654280`.
- `python3 findings/harness/fee-event-series.py`:
  `withdraw_fee_moves=0 request_fee_moves=0 events=0` over **100** blocks
  `[26,761,843, 26,761,943]` ⇒ fee **0.736866 %** (`7,368,655,560,654,280`), set at 26,761,323,
  has held **620** blocks. Cursor advanced to 26,761,943.
- **Authority probe (due s136, 3-tick cadence from s133)** —
  `RPC=https://eth.drpc.org python3 findings/harness/withdraw-manager-authority.py` at
  26,761,954: code size 8,872 B, no EIP-1967 impl/admin/beacon slot (not a proxy);
  `updateWithdrawFee` accepted **only** from the setter EOA `0x6d3b…e6e6` (`fee: OK`,
  `fee+1: OK`); manager EOA / router / poolsTreasury / stETH AmmTreasury / stETH AM vault /
  control EOA / zero all revert `0x068ca9d8` (IPOR_014, not authorised); role 902 admin role 100,
  `getRoleAdmin(100) = 1`, `hasRole(902, setter) = true` and `hasRole(902, ·) = false` for every
  other candidate. **No membership change since s133** ⇒ crawler not run (rule 84).

## 7. NOT measured this tick (recorded, never flat)

- The rebase due **2027-01-02T12:00:11Z** had **not** occurred at head 26,761,942 — 2,580 blocks
  short of the low block edge (26,764,522 − 26,761,942 = **2,580**). (The stETH `float` is bit-identical across 7 ticks; the log-free
  detector of S134/M-473.) No new prereg written (M-576 adjudicated, rules 98/191).
- `fee-edge-four-pool.py` NOT re-run: the S157/M-574 re-pin trigger did not fire (fee quiet,
  AM `totalSupply` constant, stETH `idle` unmoved).
- Third-party inlined code (`ABDKMathQuad`, OZ) was read as a unit, not re-audited line by line.

## 8. Verdict

**NOT PAYABLE; S28 stands.** C-136 is a class eliminated by measurement, not a candidate: the
only arithmetic `unchecked` site in IPOR's own code is provably non-wrapping for every input,
and the two rounding-direction asymmetries adjacent to it are bounded by one wad unit and run
adverse to the actor who would exploit them. No in-scope contract's behaviour changes.
