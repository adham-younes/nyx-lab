# P5 — Lombard consortium: the last link in the mint chain, reviewed

Scope: `programs/consortium` (LomuEULX…), 1,060 lines, in scope on the $500k programme. Purpose: decide
whether a notarized payload can be validated without genuine threshold signatures from the current valset.

## Properties verified by reading the code (OBSERVED)
| # | property | code | verdict |
|---|---|---|---|
| 1 | signature verification | `check_signature` recovers the pubkey over the payload hash, tries v=27 then v=28, compares to the valset key | **sound** (no malleability path: the recovered key must equal the stored validator key) |
| 2 | one validator = one vote | `if !session.signed[index] && check_signature(…) { signed[index]=true; weight += weights[index] }` | **sound** (repeat indices inside one call are also skipped) |
| 3 | threshold | `require!(session.weight >= config.current_weight_threshold)` | **sound** |
| 4 | session isolation per epoch | Session PDA = `[SESSION_SEED, current_epoch, payer, payload_hash]` | **sound** — old-epoch sessions are unreachable after a valset change |
| 5 | valset rotation cannot reuse a stale validation | `update_valset` requires `validated_payload.latest_epoch == config.current_epoch` **and** `epoch == current_epoch+1` **and** `height > current_height` | **sound** |
| 6 | the validated marker is global, the session is per-payer | `validated_payload` = `[VALIDATED_PAYLOAD_SEED, hash]`; `finalize_session` requires threshold weight in the caller's own session | **sound** — a third party re-posting public signatures gains nothing (the signatures only certify the same payload hash) |

## Observations that are real but not payable
- `post_session_signatures` indexes `config.current_validators[*index as usize]` with a caller-supplied `u64`.
  An out-of-range index panics the program → the transaction fails. **Self-DoS only**, no state corruption,
  no cross-account effect. (Anchor's `Vec` deserialization is bounds-checked, so no OOB read either.)
- `Session::size()` adds 8 bytes for an "epoch" field the struct does not have → accounts are allocated 8
  bytes larger than needed. Waste of 8 bytes of rent per session; no security effect.
- `close = payer` on `session_payload` / `session` and the payer-keyed seeds mean only the creator can close
  his own accounts — no griefing of another user's state.

## What is still unread in this program (honest residual)
- `utils/session_payloads.rs` (227 lines): the binary parsing of `DepositV1` / `UpdateValSetPayload`
  (`validate_valset()`, length fields, offset arithmetic) — the place where a malformed payload could
  desynchronise what is signed from what is executed.
- `set_initial_valset.rs` / `set_initial_valset_from_session.rs`: genesis path (privileged, but the
  `from_session` variant may not be).
- `close_session_for_epoch.rs`.

## Status
Chain of custody for a mint, end to end: payload hash → consortium validation → global validated-PDA →
`init`-guarded spent-PDA → recipient/chain/token binding → PDA-signed mint. **Six of six consortium
properties hold and four of four router gates hold.** No forged-mint path found. No bug claimed; the
remaining surface is the payload parser listed above.
