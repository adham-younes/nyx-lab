# P4 — Lombard: the mint chain, link by link (hypotheses tested, not asserted)

Target: `asset_router` (Lom9TMiP…) on Solana, Immunefi $500k programme. The only impact that pays Critical
here is "direct theft of user funds" — on a mint/burn router that means **minting LBTC without a BTC deposit**.
So the whole review is: what has to be forged to make `execute_mint` run with an attacker-chosen amount?

## The four gates between an attacker and `execute_mint` (OBSERVED, code read)
| gate | code | verdict |
|---|---|---|
| 1. payload integrity | `require!(mint_payload_hash == sha256(&mint_payload))` | **sound** |
| 2. payload was validated | `consortium_validated_payload` — `owner = config.consortium`, PDA `[VALIDATED_PAYLOAD_SEED, hash]` with `seeds::program = config.consortium` | **sound** (must be a PDA the consortium program itself created for this exact hash) |
| 3. replay | `deposit_payload_spent` — `init` (not `init_if_needed`) PDA `[DEPOSIT_PAYLOAD_SPENT_SEED, hash]` | **sound** (second use cannot re-init) |
| 4. destination binding | `destination_chain_id == CHAIN_ID`, `token_address == config.native_mint`, `recipient == recipient.key()` | **sound** |

Optional gate 5, when bascule is configured: CPI into `bascule::validate_withdrawal` with a PDA signer
`[BASCULE_VALIDATOR_SEED]`, so the deposit id must be `Reported` (or below threshold) and is then marked
`Withdrawn`.

## Hypotheses from P3 — both tested and REFUTED
1. **"`report_deposit` can overwrite `Withdrawn` back to `Reported`."** — REFUTED. `report_deposit` matches
   only `DepositState::Unreported`; every other state falls into `_ => emit!(AlreadyReported{..})` and the
   state is not written.
2. **"A validator can consume a legitimate deposit id (griefing → freezing)."** — technically yes but
   **out of scope**: `Validator`/`Reporter` accounts are role-gated, and the programme excludes impacts that
   require access to privileged addresses without a privilege modification.

## `invoke_signed` — both sites reviewed
- `utils::execute_mint`: signs with the fixed-seed `TOKEN_AUTHORITY_SEED` PDA and passes the caller's
  `mint_authority` as the authority — a wrong authority can only make the CPI fail, never mint.
- `change_auth`: `set_authority(MintTokens)` from `current_auth` → `new_auth`, PDA-signed; gated by the admin
  instruction wrapper.

## What is left in the mint chain — exactly one link
**The consortium program's signature verification** (`programs/consortium`, 1,060 lines): what makes the
consortium create the `[VALIDATED_PAYLOAD_SEED, hash]` PDA in the first place. If a payload can be validated
with fewer signatures than the threshold, with a replayed notary signature, or with a signer set that the
attacker controls, every gate above is bypassed in one step. That is the next read, and it is where the
$500k actually sits.

## Status
Three of four links verified sound; two P3 hypotheses closed by reading the code; no bug claimed. Nothing here
is submittable yet.
