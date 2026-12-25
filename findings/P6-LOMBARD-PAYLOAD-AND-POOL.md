# P6 — Lombard: payload parser + CCIP pool guards (closing the last two surfaces)

## 1. `consortium/src/utils/session_payloads.rs` (227 lines) — parser review
| property | code | verdict |
|---|---|---|
| ABI word → u64 with overflow rejection | `u64_from_abi_word(...).ok_or(AbiWordOverflow)` | **sound** |
| no pre-allocation with an attacker length | `Vec::new()` + `push` in a loop bounded by `read_exact` | **sound** |
| selector checked first | `selector_bytes != UPDATE_VALSET_SELECTOR → WrongPayloadSelector` | **sound** |
| truncation / trailing bytes | `read_exact` on every field + `if !reader.buffer().is_empty() → LeftoverData` | **sound** |
| valset sanity | `MIN <= len <= MAX`, `epoch > 0`, `threshold > 0`, `len(validators)==len(weights)`, every weight > 0, **O(n²) duplicate-validator rejection** | **sound** |
| pubkey field length | must equal `VALIDATOR_PUBKEY_SIZE+1`, then the 0x02/0x03/0x04 prefix is skipped | **sound** |

**Hardening note (not payable, not attacker-reachable):** `validate_valset` accumulates `sum += weight` and
`post_session_signatures` accumulates `session.weight += weights[index]` with plain `u64` addition. A valset
whose weights are near `u64::MAX` wraps these sums in release builds. Reaching that state requires the
*incumbent* notary set to threshold-sign such a payload, so no attacker path exists — it is a
defence-in-depth item (checked_add), not a vulnerability.

## 2. `lombard_token_pool` — the CCIP mint/burn guards
| direction | guard | verdict |
|---|---|---|
| lock/burn (outbound) | `address = state.config.router_onramp_authority @ InvalidPoolCaller` | **sound** |
| release/mint (inbound, the dangerous one) | `owner = state.config.router @ InvalidPoolCaller` — the calling account must be owned by the router program | **sound** |
| token program / pool signer / RMN remote | `address = state.config.{token_program,pool_signer,rmn_remote}` | **sound** |

## What this closes
The two attack classes that pay Critical on this programme are now both verified closed by reading the code:
1. **forged mint** — payload hash → consortium validation (6/6 properties) → global validated PDA →
   `init`-guarded spent PDA → recipient/chain/token binding → PDA-signed mint (4/4 gates).
2. **unauthorised CCIP mint** — both pool directions are caller-constrained.

## Residual (honest)
`asset_router`: `mint_with_fee.rs`, `redeem.rs`, `redeem_for_btc.rs`, `gmp_receive.rs` (the fee and the
burn/redeem economics — theft-of-funds there means redeeming more BTC/LBTC than burned, or a fee bypass);
`bridge` (GMP message construction/replay); 72 `AccountInfo` sites not yet individually reviewed.
