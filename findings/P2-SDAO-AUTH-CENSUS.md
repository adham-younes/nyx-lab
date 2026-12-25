# P2 — StackingDAO: authorization census — "can anyone move balances without privilege?"

Question answered: **is there an unauthenticated balance-moving path?** Method: mechanical census of every
`define-public` in the 11 in-scope contracts read so far, scoring each body for (a) a privilege gate
(`check-is-protocol` / owner / dao-or-extension) and (b) fund movement (`stx-transfer?`,
`mint-for-protocol`, `burn-for-protocol`, `as-contract?`, `ft-transfer?`).

| contract (chain source) | public fns | gated | move funds | **ungated + moves funds** |
|---|---|---|---|---|
| stx-reserve-v2 | 16 | 15 | 9 | **0** |
| stbtc-reserve | 7 | 7 | 4 | **0** |
| data-stx-v2 | 1 | 1 | 0 | 0 |
| data-stbtc-v1 | 2 | 2 | 0 | 0 |
| data-pools-stbtc-v1 | 3 | 3 | 0 | 0 |
| ststxbtc-data-v2 | 3 | 3 | 0 | 0 |
| signer-admin-v1 | 1 | 1 | 0 | 0 |
| stbtc-token | 5 | 3 | 3 | 1 (`transfer`, standard FT) |
| stacking-dao-core-ststxbtc-v2 | 12 | 8 | 4 | 4 (all user entry points) |
| swap-ststx-ststxbtc-v4 | 2 | 0 | 2 | 2 (both user entry points) |

**Total: 62 public functions, 6 ungated fund-moving — every one of them is a user entry point.**

## Each of the 6, verified by reading the body
| function | whose funds can move? | proof |
|---|---|---|
| `core-ststxbtc.deposit` | caller's STX only | `(stx-transfer? stx-amount tx-sender .stx-reserve-v2)`; mint target `tx-sender` |
| `core-ststxbtc.init-withdraw` | caller's stSTXbtc only | `transfer … sender current-contract` with `sender = tx-sender`; NFT minted to `sender` |
| `core-ststxbtc.withdraw` | the NFT owner's claim only | `(asserts! (is-eq nft-owner tx-sender) ERR_WITHDRAW_NOT_NFT_OWNER)`; pays `receiver = tx-sender` |
| `core-ststxbtc.withdraw-idle` | caller's stSTXbtc only | `burn-for-protocol ststxbtc-amount receiver` (`receiver = tx-sender`); pay split `fee→treasury + stx-user→receiver` decrements `idle` by exactly the full amount |
| `swap.swap-ststx-for-ststxbtc` | caller's stSTX only | `transfer … user current-contract` with `user = tx-sender` |
| `swap.swap-ststxbtc-for-ststx` | caller's stSTXbtc only | `transfer … user current-contract` with `user = tx-sender`; idle check before burn |
| `stbtc-token.transfer` | standard SIP-010 rules | no mint/burn; mint/burn are `mint-for-protocol` / `burn-for-protocol`, both gated |

**Verdict — OBSERVED: no unauthenticated balance-moving path in the 11 contracts read.** Every privileged
state change (fee, shutdown flags, escrow lists, withdrawal records, reserve ledgers) requires
`dao check-is-protocol`, and every fund-moving public function is scoped to `tx-sender`.

## Not yet read (honest residual)
- `stx-reserve-v2` `request-stx-for-staking` / `return-stx-from-staking-split` (lines 215–268): the only place
  the `staking` and `balance` ledgers meet — authorization is gated (census), economic consistency unreviewed.
- 25 of the 37 in-scope assets are not yet fetched (the page paginates; only the stSTX/stSTXbtc/stBTC core set
  is covered).
