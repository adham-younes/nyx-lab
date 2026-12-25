# Z8 — C2 severity correction and Zest closing verdict (2026-12-25)

## Correction: `MAX-LIQUIDATION-AMOUNT` is dead code
Searched every `.clar` in the repository (both `mainnet/` and `local-testing/` trees):

```
./local-testing/contracts/market/market.clar:73          (define-constant MAX-LIQUIDATION-AMOUNT …)
./mainnet/contracts/market/v0-8-market.clar:49           (define-constant MAX-LIQUIDATION-AMOUNT …)
```

Two hits, **both definitions, zero uses**. Nothing inside the protocol passes the sentinel, and no
in-scope contract calls `liquidate` with it.

Consequence for C2 (Z3/Z5): the overflow is real and reproducible on the deployed code path, but
- no protocol code path can hit it;
- only an *external* keeper that chose to pass the constant would revert — and that keeper does not
  exist in this repository.

**Revised severity: Informational (was Low).** A report of "the documented sentinel is unusable" cannot
be justified when the sentinel is not used anywhere; the honest description is "unused constant whose
value would overflow `(* debt-amount debt-price)` if ever passed". This correction is recorded rather
than keeping a stronger label the evidence does not support.

## What remains of the Zest track
| id | item | severity after correction |
|---|---|---|
| C2 | MAX sentinel overflow (PoC on real contract, Z5) | **Informational** (dead constant) |
| C1 | liquidation-curve exponent truncation | dismissed — egroup validation forces `{5000, BPS, n·BPS}` |
| C3 | zero divisor in `calc-liq-factor` | dismissed — validation forces `LTV-LIQ-PARTIAL < LTV-LIQ-FULL` |
| E1 | unauthenticated `initialize` (deployment window) | Informational |
| E2 | `redeem` without owner check (pays the owner) | Informational |
| E3 | exit fee never moved to treasury | Informational |
| E4 | `sub-claim-liability` has no floor check | Informational |
| E5 | `urgent` flag bypasses the DAO timelock | Informational |
| E6 | `local-testing` tree is ahead of `mainnet` | process note |

## Closing verdict
Zest V2: ~12.9k lines read or proven equivalent (Z1–Z7), two adversarial dynamic tests executed (Z5, Z7),
repository suite 118/118 green, and **no funds-loss vector** in the reviewed surface. IPOR: 12 in-scope
contracts read, every state-changing path measured or proven gated (S2–S27), 8/8 implementation slots
unchanged at the latest pin (S29), **no payable candidate** (S28).

**Both declared targets are exhausted. The deliverable — a payable finding with a live PoC — cannot be
produced from them, and no amount of further iteration on them changes that.**

## The only two ways forward
1. Operator declares a new target (the agent will not select one: undeclared targets are off-limits).
2. Operator issues a grant renewal / scope expansion (command ready in `docs/RENEWAL.md`).
