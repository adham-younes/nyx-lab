# P9 — Lombard live deployment: Config read from mainnet (replay hypothesis closed)

## Method
Public mainnet RPC (`api.mainnet-beta.solana.com`), no wallet, no grant needed:
`getProgramAccounts` for `Lom9TMiPbqkXk8ddFooUY1gbHqt87TCmVfTfv8AHgYx` (asset_router), then decoded the single
account whose size matches the `Config` struct (331 bytes = 8 discriminator + 32*3 + 1 + 32*3 + 33 + 33 + 64).

## Result — OBSERVED, live
```
program executable        : true (owner BPFLoaderUpgradeab1e...)
accounts owned by program : 87      (83 × 8 bytes = spent-payload/session markers, 2 × 72, 1 × 331, 1 × 17)
config address            : 54Rp9ZWtZwH31PGYS7dCeXT4QgQG3o7gJ49ByhCYKtRE
admin                     : HzCyQqcAoxAHeqHAWH1RQbfw7GNUzinqSWideGj7ZtEE
pending_admin             : 11111111111111111111111111111111 (none)
treasury                  : HzCyQqcAoxAHeqHAWH1RQbfw7GNUzinqSWideGj7ZtEE   (same as admin)
paused                    : 0
native_mint               : BTCbKVgfW4xMqTWEmxVwc6pzg2c5YtQWxSpBuQDhUrpu
consortium                : LomuEULX7VPwCBVTjxsgFjBLz7HJwE8V1DyaSqXj1dc     (in-scope program)
mailbox                   : Lomsq4ZNkZQGysC1pQc2NqNiAbXQm6C8nLmKcUoESEA
bascule      (tag=1)      : E1p8P6TTe8QvKmSK7QZ3n7HtQY9hE1p9JrCwLrXnPUfn     (in-scope program)
bascule_gmp  (tag=1)      : LomeavGUocL4Rn5TboDYFQEwUp3wBKodUTRKE8KqbE6     (in-scope program)
```

## What this decides
**Hypothesis #13 is REFUTED.** `gmp_receive` only gains its replay guard through the optional
`config.bascule_gmp` CPI, and on the live deployment that field is **set** (tag = 1). Therefore every
`gmp_receive` executes `bascule_gmp::validate_mint`, whose first statement rejects an already-minted
`mint_id` (`MintPayloadState::Minted -> AlreadyMinted`). A replayed CCIP message cannot mint twice.

The read also confirms deployment hygiene: the three referenced program IDs (consortium, bascule, bascule_gmp)
are exactly the in-scope addresses published on the Immunefi scope page, and the account layout matches the
in-tree `Config` struct byte for byte (331 bytes), which is positive evidence that the reviewed source matches
what is actually deployed.

## Side observation (not payable — centralisation, excluded by the programme)
`treasury == admin` on the live config, and `paused == 0`. Every fee flows to the same key that can upgrade or
unpause — "Impacts involving centralization risks" are explicitly out of scope.

## Ledger after P9
Money paths on Lombard: mint_from_payload ✅, mint_with_fee ✅, redeem_for_btc ✅, gmp_receive ✅ (guard live),
CCIP pool both directions ✅. Hypotheses tested and closed: **13**. Payable findings: **0**.
Residual: `redeem.rs`, `bridge` program, 72 `AccountInfo` sites, StackingDAO 25/37 assets + staking ledger.
