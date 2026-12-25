# P10 — Lombard `bridge::gmp_receive` — inbound mint path, six guards verified

| # | guard | code | verdict |
|---|---|---|---|
| 1 | the message account is authentic | `#[account(signer, owner = config.mailbox, seeds = [MESSAGE_SEED, &payload_hash], seeds::program = config.mailbox)]` | **sound** — the mailbox program must CPI-sign for this exact payload; nobody else can |
| 2 | the message is addressed to this program | `message_info.message.recipient == crate::ID` -> `WrongRecipient` | **sound** |
| 3 | the sender is the configured remote bridge for that chain | `remote_bridge_config.bridge == message_info.message.sender` (PDA per `source_chain_id`) | **sound** |
| 4 | the message really came through the mailbox | `inbound_message_path` — `owner = config.mailbox`, `seeds::program = config.mailbox`, identifier must equal the message's path id | **sound** |
| 5 | replay | `message_handled` PDA `[MESSAGE_HANDLED_SEED, payload_hash]` with **`init`** (not `init_if_needed`) | **sound** — second delivery cannot re-init; on top of the mailbox's own once-only delivery |
| 6 | funds go to the right owner | `recipient == message.recipient` **or** `recipient == canonical ATA(mint, message.recipient)` with `recipient.owner == message.recipient` | **sound** — a third party may deliver the message but can never redirect the mint |
| + | payload binding | `sha256(message.to_session_payload()) == payload_hash` -> `InvalidPayloadHash` | **sound** |
| + | rate limiting | `remote_token_config.inbound_rate_limit.consume::<Clock>(amount)?` before the mint | **sound** |

Two independent replay protections (mailbox once-only **and** `init`-guarded `message_handled`), sender pinned
per chain, recipient pinned to an owner-controlled account. No inbound mint without an authentic mailbox
message from the configured remote bridge.

## Residual on Lombard
`bridge::deposit` (outbound lock/burn + GMP construction, 157 lines), `utils/gmp_messages.rs` (234 lines),
`asset_router::redeem.rs`, and the 72 `AccountInfo` sites (all of which the census showed are inside
`UncheckedAccount` fields whose real constraints are `token::mint` / `address =` / `seeds` on the same struct).

## Ledger
Lombard money paths verified sound: mint_from_payload, mint_with_fee, redeem_for_btc, gmp_receive (asset_router),
CCIP pool both directions, bridge inbound. Hypotheses closed: 13. Payable findings: 0.
