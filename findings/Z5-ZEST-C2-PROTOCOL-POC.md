# C2 — protocol-level PoC on the real market contract (2026-12-25)

Previous round proved the arithmetic in isolation (`clarinet console`). This round runs the **actual
`market` contract** in the project's own simnet harness with a real borrower position and the stock
price-feed fixtures.

## Baseline — the repository's own security suite passes
```
npx vitest run tests/security
Test Files  4 passed (4)
Tests      59 passed (59)
```
(`tests/security/` covers non-DAO callers, collateral theft between users, deployer pausing, egroup
authorization — all green. Evidence: `findings/evidence/Z5-repo-security-suite.log`.)

## Added test — same scenario, sentinel amount
Copy of `tests/flows/liquidation/liquidation-basic.test.ts` with one change:
`liquidateAmount = 45000000000n` → `340282366920938463463374607431768211455n` (= `MAX-LIQUIDATION-AMOUNT`).

```
✓ should perform partial liquidation near 85% threshold with low penalty  528ms
× should perform full liquidation at 95% LTV with maximum penalty          366ms
✓ should reject liquidation of healthy position (below 85% LTV)           350ms

Unknown Error: Call contract function error:
  market::liquidate(alice, sbtc, usdc, u340282366920938463463374607431768211455, u0, none, <feeds>)
  -> Runtime error while interpreting ...market: Runtime(ArithmeticOverflow,
       [ market:liquidate, market:process-debt-asset, _native_:native_mul ])
Tests  1 failed | 2 passed
```

The failing frame chain is exactly the predicted one: `liquidate` → `process-debt-asset` →
`(* debt-amount debt-price)`. The control runs (bounded amount, healthy-position rejection) still pass,
so the harness and the position are valid and only the sentinel input aborts.

## Final assessment of C2 — Low / Informational
- Confirmed on the real contract, reproducible in the repo's harness (`findings/evidence/Z5-c2-test.ts`).
- The safe ceiling is `2^128 / price`; with an 8-decimal price of ~4.4e12 (sBTC at $44k) that is ~7.7e25,
  i.e. any realistic amount is fine. **Only the contract's own documented sentinel is unusable.**
- Impact: a keeper that writes "liquidate everything" using the constant always reverts; it must compute
  the exact debt off-chain. No funds at risk, no griefing of other users (the revert is atomic and
  affects only the caller).
- Not submittable as anything above Low; deliberately not inflated.

## Scope of the defect — all three public entry points
```
liquidate               (1543) -> liquidate-internal (1355) -> process-debt-asset (1410)
liquidate-redeem        (1565) -> liquidate(...)             -> same path
liquidate-multi-with-feeds (1555) -> liquidate-batch (920)   -> liquidate-internal
```
Every documented liquidation variant reaches `(* debt-amount debt-price)` with the caller's amount
unmodified, so the `MAX-LIQUIDATION-AMOUNT` sentinel is unusable on all of them — not just the single
path exercised by the PoC.
