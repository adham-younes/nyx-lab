# Zest V2 — strategy-vault state/ops + DAO chain audit (2026-12-25)

Scope walked line by line this round: `zv-state-stbtc-0` (384), `zv-ops-stbtc-0` (239), `zvstBTC` (65),
`dao-multisig` (343), `dao-executor` (77), `dao-treasury` (54) — 1,162 lines.

## Authorization model — verified coherent (OBSERVED)
- **State contract** is the trust anchor: `transfer-collateral-in/out`, `set-claim`, `next-claim-id`,
  `add/sub-deposited`, `add/sub-claim-liability`, `set-fee-anchors` all assert
  `(is-eq contract-caller <engine>)`; the ops transfers assert `is-ops`; every config setter asserts
  `is-owner tx-sender` (guardian for the panic pause).
- **Token** (`zvstBTC`): `mint`/`burn` gated on `contract-caller == authorized-minter` (engine);
  `set-authorized-minter` only callable by the state contract, which itself requires an owner-gated
  proposal. `transfer` follows SIP-010 (`sender` must be `tx-sender` or `contract-caller`).
- **Ops**: `open-position`, `close-position`, `add-collateral`, `remove-collateral`, `borrow-more`,
  `stack-sbtc-to-state`, `unstack-to-state` all assert `is-trader`; token identity is pinned to
  `COLLATERAL-TOKEN` / `BORROW-TOKEN` constants.
- **DAO**: the `tx-sender == .dao-executor` checks in `dao-multisig`/`dao-treasury` are reachable only
  because `dao-executor.execute-proposal` runs the script inside
  `as-contract? ((with-all-assets-unsafe))`, which propagates `tx-sender` = executor down the stack.
  `execute-proposal` requires `contract-caller == impl` (the multisig), `multisig.execute` requires a
  signer, marks `executed: true` **before** the call (atomic revert on failure), and pins
  `(contract-of script)` to the approved script — no replay, no script substitution.

## Observations (not payable)
- **E4 — `sub-claim-liability` has no floor check** (`(- liability amount)` without `>=`), unlike
  `sub-deposited`. Today the only caller passes exactly what `fund-claim` added, so it cannot underflow;
  it is a latent panic if the accounting is ever changed. Informational.
- **E5 — `execute`'s `urgent` flag bypasses the 1-day timelock** (`or (>= now mature-at) urgent`) and the
  flag is chosen by the proposer. Threshold approvals are still required, so this is a design trade-off
  (emergency path), not a defect — but it means the timelock protects nothing against a colluding
  threshold.
- **E6 — production vs test tree drift**: `local-testing/contracts/strategy-vault/stbtc-0/zv-state-stbtc-0.clar`
  (454 lines, timelocked `request-principal-update`/`confirm-principal-update`) is **ahead** of the
  deployed `mainnet/` version (384 lines, direct owner setters). Not a vulnerability in production code;
  it does mean the test suite exercises an unpushed design, so passing tests are weaker evidence than
  they look.

## Verdict on the module
`compute-gross-nav` is conservative by construction: it floors NAV at 0, values sBTC debt through the
haircut-reduced ratio (`debt * SHARE_BASE / (raw * (1 - h))`), reads the sBTC/stBTC ratio from the
Stacks protocol rather than a price feed, and counts claim liabilities as a deduction. The only
`unwrap-panic`s on that path read balances of fixed, pinned contracts — they cannot be made to fail by a
user.

No path to a payable finding was found in this module.
