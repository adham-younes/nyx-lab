# P11 — Lombard `bridge::deposit` — outbound path, burn/message invariant

```
require!(amount > 0)
execute_burn(sender_token_account, amount, mint, sender)      // burn first
BridgeTokenMsg { destination_token_address, sender, recipient, amount, optional_message }
cpi_send_message(msg_body, remote_bridge_config.bridge, caller, FEE_ADJUSTMET_BASE - sender_config.fee_discount)
```
| property | code | verdict |
|---|---|---|
| burn == message amount | `amount` is the same variable burned and serialised | **sound** |
| who may bridge | `sender_config` PDA over `sender.key` with `constraint = sender_config.whitelisted` | **sound** (permissioned outbound) |
| direction enabled | `remote_token_config.direction & OUTBOUND_DIRECTION != 0` | **sound** |
| destination chain binding | `remote_bridge_config` PDA over `outbound_message_path.destination_chain_id` | **sound** |
| mailbox authority | `send_message` CPI signed by the bridge `Config` PDA (`CONFIG_SEED`) | **sound** |
| fee-discount subtraction | `FEE_ADJUSTMET_BASE - fee_discount` is safe because `set_sender_config` enforces `fee_discount <= FEE_ADJUSTMET_BASE` | **sound** (guarded at the setter, not at the use site) |
| paused | `constraint = !config.paused` | **sound** |

Outbound has no rate limit in this instruction (the inbound side does). That is a missing control, not a
vulnerability: it can only let a whitelisted sender move more value out than a limit would allow, and
"lack of liquidity" effects are explicitly out of scope in this programme.

## Ledger after P11
Money paths verified sound on Lombard: asset_router mint_from_payload / mint_with_fee / redeem_for_btc /
gmp_receive, CCIP pool both directions, bridge gmp_receive (inbound) and bridge deposit (outbound).
Hypotheses closed: 14. Payable findings: 0.

## Residual (391 lines, all non-money-path helpers)
`bridge/src/utils/gmp_messages.rs` (234) — message (de)serialisation shared by both directions;
`asset_router/src/instructions/redeem.rs` (157) — the non-BTC redemption variant.
Plus StackingDAO: 25 of 37 in-scope assets and the two staking-ledger paths.
