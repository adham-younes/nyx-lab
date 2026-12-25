# P8 — Lombard `mint_with_fee`: can more LBTC be minted than the payload authorises?

Code (asset_router/src/instructions/mint_with_fee.rs, body from line 150):

```
// same gates as mint_from_payload: chain id, native/route token, recipient binding, bascule CPI
let mut amount = deposit_payload.amount;
verify_ed25519_instruction(instruction_sysvar, recipient.owner, fee_payload, fee_signature)   // fee authorised by the recipient
let fee  = FeeAction::from_bytes(&fee_payload)?.validate_fee(token_config.max_mint_commission)?;  // action + chain + program + <= max
require!(fee < amount)  -> FeeGTEAmount
amount -= fee;
execute_mint(treasury_token_account, fee);      // fee -> treasury
execute_mint(recipient,               amount);   // rest -> recipient
```

**Invariant (OBSERVED):** `fee + amount == deposit_payload.amount` exactly — the two mints partition the
payload amount, the fee permit is Ed25519-signed by the **recipient's own owner key** and bounded by
`max_mint_commission` and by `fee < amount`, and the payload itself passed the same consortium/bascule gates
as `mint_from_payload`. There is no branch that mints without a validated payload and none that mints more
than the payload amount.

`FeeAction::validate_fee` additionally binds the permit to: the fee action tag, the Lombard chain id
(16-byte prefix) and the verifying contract (16-byte program-id prefix).

## Ledger of Lombard money paths after P4–P8
| path | invariant tested | result |
|---|---|---|
| mint_from_payload | forged payload impossible (hash → consortium → spent PDA) | sound |
| mint_with_fee | minted total == payload amount; fee recipient-signed and capped | sound |
| redeem_for_btc | BTC out == LBTC burned; fee to treasury; dust enforced | sound |
| CCIP pool (both directions) | caller must be router / onramp authority | sound |

## Residual
`redeem.rs`, `gmp_receive.rs`, `bridge`, 72 `AccountInfo` sites; StackingDAO 25/37 assets + staking ledger.
No bug claimed.
