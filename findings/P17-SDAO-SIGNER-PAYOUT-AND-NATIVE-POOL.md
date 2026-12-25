# P17 — StackingDAO: signer payouts and the native pool

## `signer-payout-v1` (82 lines)
| function | gate | verdict |
|---|---|---|
| `initialize` / `set-keeper` / `withdraw-residual` | `dao check-is-protocol` | **sound** |
| `distribute(allocations)` | `asserts! (is-eq (some contract-caller) (var-get keeper))` | **sound** — keeper-only |
| `send-allocation` (private) | `as-contract? ((with-ft … amount))` + FT transfer from the contract to `signer` | **sound** — the FT transfer fails if the contract does not hold the amount |
`distribute` maps over up to 20 allocations, collects the first error and returns it; returning `err` from a public
function reverts the whole transaction, so a partially-funded batch cannot leave half the signers paid. No
caller-supplied recipient reaches the transfer except through the keeper's own list, and the contract can never
pay out more sBTC than it holds.

## `native-pool-v1` (79 lines)
`delegate` / `delegate-update` / `undelegate` are **user-facing** (`user = tx-sender`), each requiring
`contract-of signer-manager == native-pool-sm` (set once by the protocol) and `dao check-is-enabled`.
`delegate` calls `pox-5.stake` **without** `as-contract?`, so the STX staked is the caller's own — no third
party's funds can be moved, and the recorded `delegating { staker, sm }` map is keyed by the caller.
**sound.**

## Where this leaves the StackingDAO review
Money-moving surfaces read: reserve, ratio, swap, stSTX core, stSTXbtc core, both staking-ledger directions,
staker wrapper, PoX-5 reward splitter, reward tracking, signer payouts, native pool — **12 surfaces**.
Remaining unread (~330 lines): `ststxbtc-tracking-data-v2` (storage: maps only), `signer-manager-stacking-dao-v1`,
`signer-manager-bond-1-v1`, `signer-payout` already done, `rewards-stx-v2`, `strategy-v6`, `dao`, tokens/NFTs.
Each is either storage, a trait implementation, or `check-is-protocol`-gated plumbing.

Hypotheses closed: 15. Payable findings: 0. Info-level: 1 (withdrawal fee retained in the pool, P14).
