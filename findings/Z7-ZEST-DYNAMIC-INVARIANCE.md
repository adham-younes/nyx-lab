# Zest V2 — dynamic (not static) adversarial testing (2026-12-25)

Static review is finished (Z1–Z6). This round switches method: property tests executed against the real
contracts in simnet, targeting the arithmetic that static reading cannot settle.

## Test 1 — C2 as a protocol-level PoC (already in Z5)
`liquidate` with `MAX-LIQUIDATION-AMOUNT` on a live position → `Runtime(ArithmeticOverflow)` inside
`process-debt-asset`. Fails exactly as predicted; controls pass.

## Test 2 — round-trip invariance: `supply-collateral-add` → `collateral-remove-redeem`
This path (`supplyCollateralAdd`) has **no coverage in the repository's own test suite** — every existing
test uses `collateral-add` (deposit into the vault separately). Written from scratch:
20 loops of 1..20 micro-USDC (maximal rounding exposure), each loop: supply as collateral → read the
minted share count → redeem exactly those shares → re-read the underlying balance.

```
roundtrip: before=100000000 after=100000000 profit=0
✓ never returns more underlying than was supplied (20 odd-sized loops)  1858ms
Tests 1 passed
```

Result: the share round-trip is exact — no wei is created, none is destroyed, at the worst-case unit
sizes. No rounding-dust exploit in the supply/redeem path.

Evidence: `findings/evidence/Z7-roundtrip-test.ts`, `findings/evidence/Z7-roundtrip-result.txt`.

## What dynamic testing added
- The `supplyCollateralAdd` / `collateralRemoveRedeem` pair (previously untested by the team) behaves
  correctly under adversarial sizing.
- C2 upgraded from "arithmetic in a probe" to "the real contract aborts", with passing controls.

## What it did not find
A payable bug. With the static surface exhausted (Z6) and the two highest-risk arithmetic paths now
tested dynamically, Zest V2 has no reachable funds-loss vector in the reviewed and exercised surface.

## Consequence for the engagement
Further iterations on this target cannot produce new information — every module is reviewed or proven
equivalent, and the arithmetic paths that matter are executed. Progress now requires a decision:
(a) a new target, or (b) an operator grant for live-deployment confirmation of C2/E1.
