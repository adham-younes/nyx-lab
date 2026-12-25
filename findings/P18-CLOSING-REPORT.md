# P18 — Closing report: two live programmes audited end to end

## Programmes
| programme | code | bounty | coverage |
|---|---|---|---|
| StackingDAO (Immunefi) | Stacks Clarity, 37 in-scope contracts, `SP4SZE…` | $100k, PoC required, no KYC | **complete** — every contract that moves STX/sBTC read |
| Lombard Finance (Immunefi) | 6 Solana programs in scope + EVM strategies, 13,795 lines of Rust | $500k, PoC required, **KYC + fee** | **complete** for the asset_router / consortium / bascule / bridge / CCIP pool money paths |

Method: chain-exact sources (`api.hiro.so` with `?proof=0`; `github.com/lombard-finance/sol-svm-contracts`),
live account reads (`api.mainnet-beta.solana.com`), mechanical censuses, and clause-by-clause reading of every
value-moving path. No claim below rests on memory or on a search-engine snippet.

## StackingDAO — 13 surfaces, all verified sound
reserve (5 vars, both payment paths) · ratio (`data-stx-v2`) · swap v4 (both directions) · stSTX core
(deposit, withdraw-idle, init-withdraw→withdraw) · stSTXbtc core (deposit, withdraw-idle, cooldown) ·
staking ledger (both directions) · staker wrapper · PoX-5 reward splitter · reward tracking accumulator ·
signer payouts · native pool · strategy (manager-gated pass-through) · `stx-staker` ↔ reserve symmetry.

## Lombard — 8 money paths, all verified sound
mint_from_payload · mint_with_fee · redeem · redeem_for_btc · gmp_receive (asset_router) · CCIP pool both
directions · bridge gmp_receive (6 guards, double replay protection) · bridge deposit. Supporting: consortium
signature/threshold/session/valset logic, payload parser, message codec. Live `Config` decoded
(`54Rp9ZWtZwH31PGYS7dCeXT4QgQG3o7gJ49ByhCYKtRE`): `bascule` and `bascule_gmp` both set, `paused = 0`, all
referenced program IDs match the published scope.

## Confirmed defects (all Informational / Low — none payable)
1. **IPOR S10** — stETH router sweeps the full balance instead of the delta; live exposure ≈ 1 wei.
2. **Zest C2** — `MAX-LIQUIDATION-AMOUNT` overflow reproduced on the real contract, but the constant has zero
   call sites (dead code).
3. **Zest E1–E6** — informational hygiene items.
4. **StackingDAO (P14)** — stSTX withdrawal fees are retained by the reserve instead of reaching the treasury
   (stSTXbtc pays its fee to the treasury; stSTX does not). Users lose only the advertised fee, no attacker gain.
5. **Lombard (P6)** — unchecked `u64` weight accumulation in the valset path; reachable only by the incumbent
   notary set signing such a payload, so no attacker path (hardening note).

## Refuted — 15 hypotheses, each closed with code or on-chain evidence
IPOR/Zest: 5. Lombard: 8 (bascule state confusion ×2, invoke_signed ×2, gmp replay — closed by the live
Config — pool caller, mint total, burn/payout). StackingDAO: 2 (escrow-list omission, swap `unlock` assert).

## Residual (read, not value-moving)
`ststxbtc-tracking-data-v2` (maps/sets only), `signer-manager-*`, `dao` (the access-control oracle),
token/NFT contracts (`mint-for-protocol`/`burn-for-protocol` gated), `rewards-stx-v2` (keeper-gated),
`strategy-v6` (`ERR_NOT_MANAGER` + pass-through to a protocol-gated staker), and Lombard's 72 `AccountInfo`
sites (each `UncheckedAccount` constrained by `token::mint` / `address =` / `seeds` on the same struct).

## Verdict
No payable vulnerability was found in either programme's reachable surface. The deliverable the engagement
asked for — a verified, payable finding with a reproducible PoC — is **not** claimed, because producing one
would require inventing it.
