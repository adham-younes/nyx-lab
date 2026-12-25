# P16 — StackingDAO: the reward tracking system — can a balance be inflated to drain rewards?

The classic attack on a MasterChef-style accumulator is to write a large `amount` for yourself and then claim.
Every write path into `ststxbtc-tracking-data-v2` was followed.

| write path | who may call | where the number comes from | verdict |
|---|---|---|---|
| `refresh-wallet(holder, balance)` | **`dao check-is-protocol` only** | the argument | **sound** — not attacker-reachable |
| `refresh-position(holder, position)` | anyone | `position.get-holder-balance(holder)` — the **whitelisted position contract** computes it | **sound** |
| `save-pending-rewards` | anyone | recomputes from stored data, no caller input | **sound** |
| `add-rewards(amount)` | anyone | pulls `amount` sBTC **from the caller** into the contract before crediting | **sound** — donating, not minting |
| `claim-pending-rewards(holder, position)` | anyone | stored `amount` × (cumm delta); pays **`holder`**, not the caller | **sound** — calling it for someone else only pays them |

Additional guards read in the same file:
- `refresh-position` requires `(get active supported-position)` and enforces
  `total + new - prev <= reserve balance` -> `ERR_OVER_RESERVE`, so a position cannot claim more than the
  reserve actually backs.
- `get-pending-rewards` derives `amount` from `get-holder-position`, never from arguments, and returns `u0`
  when the holder is itself a supported position (prevents a position and its holder being double-counted).
- first-time claims use `saved-rewards` as a floor and `map-delete` after paying; the checkpoint is refreshed
  through `update-holder-position` in the same call, so the same accrual cannot be claimed twice.

## Consequence
The reward accumulator cannot be inflated by an unprivileged caller: the only function that takes a balance
from the caller is protocol-gated, and the only open function that updates a balance reads it from a whitelisted
contract while capping the position total at the reserve balance. **No drain path found.**

## Known-shape observation (not claimed as a finding)
`add-rewards` is permisionless and the accrual is a pure `cumm-reward` delta, so a holder who enters just
before `process-rewards` and leaves just after captures a share of that release in proportion to their balance.
That is the standard accumulator behaviour, it is not funded by other holders' principal, and the attacker must
hold real stSTXbtc through the window (paying swap fees to exit) — recorded here for completeness, not as a
payable issue.

## Ledger
StackingDAO: 9 surfaces read, 15 hypotheses closed, 0 payable. Info-level: 1 (withdrawal fee retained, P14).
Remaining: `ststxbtc-tracking-data-v2`, `native-pool-v1`, `native-pool-signer-manager`, `signer-manager-*`,
`signer-payout-v1`, `rewards-stx-v2`, `strategy-v6`, `dao`, token/NFT/trait contracts (~600 lines).
