# T1 — New target opened: ENSv2 (`ensdomains/contracts-v2`)

## Why this target (evidence, not preference)
| criterion | measurement |
|---|---|
| programme | ENS on Immunefi — **$250,000** max, contracts in scope |
| code freshness | `github.com/ensdomains/contracts-v2` last pushed **2026-12-22** (3 days before this pass) — a new generation of the protocol, not the audited v1 |
| size | 120 `.sol` under `contracts/src`, **16,037 lines** (the rest of the 193 files / 42k lines are mocks, testnet fixtures and tests) |
| access | public repository, chain-exact sources, no KYC to read; submission requires the operator |
| overlap | none with Lombard (Solana) or StackingDAO (Clarity); entirely new attack surface |

## Surface map (by risk, not by size)
| area | files | lines | why it matters |
|---|---|---|---|
| `src/hca/` — owner/session validators, funding sessions | 3 | 2,083 | signature validation + session scoping + funding = the closest analogue to the consortium logic that has produced every real bridge bug |
| `src/registry/PermissionedRegistry.sol` + `WrapperRegistry.sol` | 2 | 1,001 | ownership, resource allocation, wrappers = tokenised name ownership |
| `src/access-control/EnhancedAccessControl.sol` | 1 | 486 | the root of authority for everything else |
| `src/universalResolver/` | 3 | 826 | resolution paths fed by caller-supplied data (classic injection surface) |
| `src/reverse-registrar/L2ReverseRegistrar.sol` · `src/dns/DNSTLDResolver.sol` | 2 | 791 | cross-chain and DNS-origin claims |
| `src/erc1155/ERC1155Singleton.sol` · `src/registrar/…` | 4 | 1,539 | token semantics, rent and pricing |
| remaining (migration, testnet, interfaces, libs) | – | ~9,300 | supporting |

## Plan (ordered by expected value)
1. **HCA validators** — enumerate every `ecrecover`/signature path, every session-scoped permission, and every
   funding-session balance transition; look for a session that outlives its scope, a signature that validates
   twice, or a funding path that releases more than it locked. (Mirrors the Lombard consortium method that
   closed six properties in 1,060 lines.)
2. **EnhancedAccessControl + PermissionedRegistry** — mechanical census of every state-changing function and its
   authority check; any function missing a role where a sibling has one.
3. **Universal resolver / DNS / reverse registrar** — caller-supplied data reaching storage or a cross-contract
   call without normalisation.
4. Only then the token/registrar/pricing surfaces.

## Baseline hygiene for this target
`contracts/` is a Foundry project (`package.json` + `contracts/` layout). Toolchain to verify before the first
finding: `forge build` must succeed on the pinned commit, then `forge test` for the existing suite, so any PoC
is written against the same harness the maintainers use.
