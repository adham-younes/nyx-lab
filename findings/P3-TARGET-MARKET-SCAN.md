# P3 — new-target market scan (2026-12-25) + Lombard Solana first pass

## How this was gathered
Tavily is hard-blocked (`HTTP 432 — plan usage limit`) on every query. So the scan used: the Immunefi
program list rendered in a browser, the Immunefi scope pages, the GitHub API, and the chain/contract-source
APIs. No search-engine result is quoted here — every fact below was read from a live page or an API response.

## The market — Immunefi, 149 active programs (list page, "last updated Dec 24th 2026")
| program | max bounty | note |
|---|---|---|
| Ethena | **$3,000,000** | Triaged, largest in the market, heavily audited |
| Lombard Finance | **$500,000** | Bitcoin, **Solana programs in scope** (below) |
| DeXe Protocol | $500,000 | |
| SSV Network | $250,000 | |
| ENS / Cosmos / Spark / The Graph | $50,000–250,000 | |
| StackingDAO | $100,000 | Clarity — our current track (P1/P2) |

## Lombard Finance — scope VERIFIED (read from the program page, not assumed)
`https://immunefi.com/bug-bounty/lombard-finance/scope/` — **53 assets, 29 impacts**, PoC required,
**KYC required**, **non-refundable submission fee**, arbitration enabled.
Six **Solana** programs from `github.com/lombard-finance/sol-svm-contracts` are explicitly listed with their
program IDs: `asset_router` (Lom9TMiP…), `bascule` (E1p8P6TT…), `bascule_gmp` (LomeavGU…), `bridge`
(Lomva5kT…), `consortium` (LomuEULX…), `lombard_token_pool` (Lomb8TTC…). Also in scope: the EVM strategy
suite (`MultiAssetWithAsyncRedemptionStrategy`, `Shard`, `BlocklistOracle`, `MerkleAllowlistValidator`,
converters).
In-scope impacts include **direct theft of user funds (Critical)** and **temporary freezing > 10 days (High)**.

## Code measured (repo cloned, `pushed_at` 2026-11-26 — four weeks old)
| program | lines | what it is |
|---|---|---|
| lombard_token_pool | 7,007 | Chainlink CCIP burn/mint pool |
| asset_router | 2,667 | core LBTC mint/redeem + fees |
| bridge | 1,611 | cross-chain bridge (deposit/withdraw via GMP) |
| consortium | 1,060 | notary signature & payload verification |
| bascule | 814 | deposit verification layer |
| bascule_gmp | 702 | GMP reporting for bascule |
| **total** | **13,795** | all six in scope |

## Mechanical pattern scan (whole in-scope set)
- `init_if_needed`: **17** — every one is PDA-seeded (`seeds = […]`) and role-gated (`payer = admin` +
  `constraint` on existing roles). No unguarded re-init found at this level of inspection.
- `AccountInfo` (unchecked): **72** — needs per-site review (CPI/remaining_accounts contexts).
- `invoke_signed`: **2** (asset_router + consortium) — each needs a signer-seed audit.
- `unchecked`: **1**.

## First-pass observation on `bascule::validate_withdrawal` (to verify, not yet a finding)
```rust
DepositState::Unreported if amount >= bascule_data.validate_threshold => err!(EWithdrawalFailedValidation)
DepositState::Unreported => { *state = DepositState::Withdrawn; emit!(WithdrawalNotValidated{..}) }
```
An **unreported** deposit below the threshold is allowed *and permanently marked `Withdrawn`*. Two questions
that decide severity: (a) can `report_deposit` overwrite a `Withdrawn` state (state-confusion / replay), and
(b) can a validator-role call consume a deposit id that a later legitimate withdraw needs (griefing →
freezing, which is a High impact in this program)? Both are checkable in-tree next pass.

## Ranked recommendation
1. **Lombard Solana (asset_router → bridge → consortium)** — freshest in-scope code with the largest bounty
   after Ethena; PoC-able locally with `solana-program-test`. Caveat: submission fee + KYC.
2. **StackingDAO (Clarity)** — already 2 passes in (P1/P2), zero-cost, no KYC, $100k.
3. **Ethena ($3M)** — biggest payout but the most audited code in DeFi; lowest expected value per hour.
