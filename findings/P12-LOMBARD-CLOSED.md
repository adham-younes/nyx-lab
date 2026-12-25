# P12 — Lombard: codec + redeem variant closed; reachable surface exhausted with no payable finding

## `bridge/src/utils/gmp_messages.rs` (234 lines) — codec symmetry
| property | code | verdict |
|---|---|---|
| writer/parser symmetry | `to_gmp_body` = version(1) + 32×4 + 32 amount word (+optional); parser reads exactly version + 32×3 + 32 | **symmetric** — no field the writer emits is skipped or misplaced by the reader |
| version handling | v1 requires length == 129 exactly; v2 requires >= 129 | **sound** |
| amount cannot overflow | `u64_from_abi_word` rejects any of the top 24 bytes being non-zero | **sound** |
| optional payload bounded | `cmp::min(len - 129, OPTIONAL_MESSAGE_SIZE)` copy into a fixed array | **sound**, no OOB, no panic |
| short messages | `message.len() < 129 -> InvalidMessageLength` | **sound** |

## `asset_router/src/instructions/redeem.rs` (157 lines) — the non-BTC redemption
```
require amount > 0; require amount > fee; require amount - fee > token_route.min_amount
transfer_checked(fee -> treasury)
execute_burn(amount - fee)
message { amount: amount - fee }
```
Identical invariant to `redeem_for_btc`: **value out == value burned**, fee to treasury, dust enforced.
**sound.**

## Lombard — final ledger
| surface | verdict |
|---|---|
| mint_from_payload | sound |
| mint_with_fee | sound |
| redeem_for_btc | sound |
| redeem (non-BTC) | sound |
| gmp_receive (asset_router) | sound + replay guard confirmed live (P9) |
| CCIP pool, both directions | sound |
| bridge gmp_receive (inbound) | sound, double replay protection |
| bridge deposit (outbound) | sound |
| consortium (signatures, sessions, valset rotation) | sound |
| payload parser (consortium) | sound |
| message codec (bridge) | sound |
| live deployment identity | Config decoded on mainnet; layouts and program IDs match the reviewed source |

Hypotheses tested and closed: **14**. Payable findings: **0**.
The only surfaces never read are the 25 of 37 StackingDAO assets and its two staking-ledger paths — a
different programme.
