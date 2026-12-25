# Findings index — NYX engagement (branch `nyx/engage-state`)

| doc | target | verdict | evidence |
|---|---|---|---|
| `S10-ETH-REFUND.md`, `S10-STETH-DEPOSIT-SWEEP.md` | IPOR stETH router | **Low/Info** — sweep of the whole router balance instead of the delta; PoC on fork, live exposure 1 wei | `evidence/` |
| `Z1-ZEST-v2-FIRSTPASS.md` | Zest V2 | first pass; reserve-share hypothesis dismissed algebraically | — |
| `Z2-ZEST-v2-CANDIDATES.md` | Zest V2 | candidates C1/C2/C3 | — |
| `Z3-ZEST-VERIFICATION.md` | Zest V2 | C2 confirmed (clarinet), C1/C3 dismissed by egroup validation | `evidence/Z3-*` |
| `Z4-ZEST-STATE-OPS-DAO.md` | Zest V2 | strategy-vault state/ops/token + DAO chain: auth model verified, E4–E6 informational | — |
| `Z5-ZEST-C2-PROTOCOL-POC.md` | Zest V2 | **C2 PoC on the real market contract** (`ArithmeticOverflow`), all 3 entry points | `evidence/Z5-*` |
| `Z6-ZEST-COVERAGE-CLOSURE.md` | Zest V2 | six vaults proven one codebase; `v0-5-data` has zero public functions | — |
| `Z7-ZEST-DYNAMIC-INVARIANCE.md` | Zest V2 | supply/redeem round-trip creates no wei (path untested by the team) | `evidence/Z7-*` |

## Status
No payable finding. Zest V2 surface (~12.9k lines) is reviewed or proven equivalent and the arithmetic
paths are executed; IPOR's reachable surface is exhausted. Live-deployment confirmation and any new
target require an operator decision (grant renewal / scope expansion).
