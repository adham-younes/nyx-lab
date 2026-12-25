# Pivot dossier — Zest Protocol V2 (Clarity / Stacks)

Prepared read-only so the pivot is a one-word decision, not a week of setup. No target interaction was
performed; everything below is public repository data fetched with the GitHub API.

## Verified (OBSERVED, 2026-12-25)
| fact | value |
|---|---|
| repo | `Zest-Protocol/zest-v2-contracts` (public) |
| language | Clarity |
| default branch | `main`, last push 2026-09-02 |
| size | 2 366 KB, 227 files, **77 `.clar` contracts** |
| sibling repos | `zest-contracts` (2026-06-23), `clarity-clmm` (2026-11-10), `zest-btc` |
| key modules | `market/market.clar`, `market/market-vault.clar`, `market/market-trait.clar`, `dao/dao-executor.clar`, `dao/dao-multisig.clar`, `dao/dao-treasury.clar`, `proposals/*` |

UNKNOWN: the exact bug-bounty program id, in-scope contract list and payout table — must be confirmed on
the program page before any submission (a deployment/scope check, not a code question).

## Why this target
- Clarity is decrypted-on-chain and integer-only: rounding, share accounting and access control are all
  readable and testable locally with `clarinet`, with no forking and no mainnet interaction.
- The IPOR engagement is exhausted on the reachable surface (see `docs/AUDIT-FINAL.md`): the only way to
  a payable finding is a surface that is actually open.

## First three hypotheses (ranked by expected value)
1. **Vault share accounting** (`market-vault.clar`): deposit/withdraw rounding direction, first-depositor
   inflation, and whether shares are priced on stale totals between accrual calls.
2. **Health factor / liquidation** (`market.clar`): threshold comparison boundaries, price-feed staleness
   checks, and whether a partial liquidation can leave the position healthier than the invariant allows.
3. **DAO execution authority** (`dao-executor.clar`, `dao-multisig.clar`): proposal replay, timelock
   bypass, and whether an authorised executor can call arbitrary contracts with the treasury's balance.

## Tooling plan (all local, no network to the target)
```bash
# inside the Kali chroot
apt-get install -y nodejs npm || true
npm install -g @hirosystems/clarinet
git clone --depth 1 https://github.com/Zest-Protocol/zest-v2-contracts
cd zest-v2-contracts && clarinet check          # static analysis of all 77 contracts
clarinet test                                   # run the shipped test-suite as a baseline
```
Then: property tests on the three hypotheses above, each reduced to a `clarinet test` case that fails on
the current code and documents the exact call sequence.

## Gate status
Reading the public repo needs no grant. Executing anything against a live deployment does: the operator
issues it with `nyx/renew-mission.sh` (tested mechanism), scope = the program's contract addresses.
