# P7 — Lombard `redeem_for_btc`: does the BTC out ever exceed the LBTC burned?

Path read: `asset_router/src/instructions/redeem_for_btc.rs` (function body from line 87).

```
fee              = native ? to_native_commission : redeem_fee + to_native_commission
require amount > fee                     -> FeeGTEAmount
amount_after_fee = amount - fee
require amount_after_fee >= token_route.min_amount   -> AmountBelowDustLimit
require script_pubkey is a supported output type     -> bitcoin_utils::get_output_type
transfer_checked(fee, payer -> treasury_token_account)          // fee leaves the user
execute_burn(amount_after_fee, from payer)                      // exactly the rest is burned
GMP body: { sender, script_pubkey, amount: amount_after_fee }   // BTC out == LBTC burned
```

**Invariant holds (OBSERVED):** the amount carried in the cross-chain redemption message is *literally the
same expression* that is burned (`amount_after_fee`), the fee is moved to the treasury before the burn, and
the dust limit is enforced on the net amount. There is no arithmetic path where the BTC released exceeds the
tokens destroyed, and no branch where the burn is skipped while the message is emitted.

## Consequence for the "theft of funds" class on this programme
| direction | invariant | verdict |
|---|---|---|
| mint (BTC in → LBTC out) | payload must be consortium-validated, hash-bound, replay-guarded | **sound** (P4/P5/P6) |
| redeem (LBTC in → BTC out) | BTC out == LBTC burned, fee to treasury, dust enforced | **sound** (this pass) |
| CCIP mint/burn | caller must be the router / onramp authority | **sound** (P6) |

## Residual, still unread (honest)
- `mint_with_fee.rs` (the fee-charging mint path, 2 `execute_mint` sites).
- `redeem.rs` (the "redeem without bridging to BTC" variant) and `gmp_receive.rs`.
- `bridge` program (GMP message construction/replay), and the 72 `AccountInfo` sites.
- StackingDAO: 25 of 37 assets, `request-stx-for-staking` / `return-stx-from-staking-split`.

No bug claimed in this pass.
