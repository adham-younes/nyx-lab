# P14 — StackingDAO: complete 37-asset inventory + the stSTX core

## Inventory closed
Scraping the programme's scope page HTML (not the paginated view) yields **37 contract identifiers**, all under
`SP4SZE494VC2YC5JYG7AYFQ44F5Q4PYV7DVMDPBG` — matching the "37 assets" headline. Sources for 15 more were
fetched chain-exact (`?proof=0`); the earlier "25 of 37 unread" is now an inventory-complete set:

| contract | lines | height | read |
|---|---|---|---|
| stx-reserve-v2 | 306 | 8,712,010 | P1/P2/P13 |
| stacking-dao-core-stx-v2 | 211 | 8,712,018 | **this pass** |
| stacking-dao-core-ststxbtc-v2 | 202 | 8,712,020 | P1/P2 |
| rewards-pox5-v1 | 208 | 8,665,595 | – |
| ststxbtc-tracking-data-v2 | 223 | 1,491,217 | – |
| ststxbtc-tracking-v2 | 220 | 1,491,256 | – |
| data-stx-v2 | 57 | 8,712,012 | P1 |
| swap-ststx-ststxbtc-v4 | 63 | 8,712,023 | P1 |
| ststxbtc-data-v2 · data-stbtc-v1 · data-pools-stbtc-v1 · signer-admin-v1 | 64/54/47/37 | – | P2 |
| stbtc-token · stbtc-reserve | 64/120 | – | P2 |
| dao · ststx-token | 144/93 | 132,118 | – |
| stx-staker-stacking-dao-v2 | 76 | 8,712,047 | – |
| native-pool-v1 · native-pool-signer-manager | 79/84 | 8,665,687/9 | – |
| signer-manager-stacking-dao-v1 · signer-payout-v1 | 106/82 | – | – |
| rewards-stx-v2 | 125 | 8,712,014 | – |
| strategy-v6 | 162 | 8,667,113 | – |
| withdraw-data-stx-v2 | 64 | 8,712,002 | – |
| ststx-withdraw-nft-v4 | 74 | 8,712,000 | – |
| + commission-sbtc-v1, consensus-staker-trait, stbtc-staker-bond-1-v2, stbtc-staker-trait, stbtc-withdraw-nft, ststxbtc-token-v2, ststxbtc-withdraw-nft-v3, withdraw-data-stbtc, signer-manager-bond-1-v1, stacking-dao-core-stbtc-v1, reward-split-calculator-v1 | – | – | – |

## `stacking-dao-core-stx-v2` — the stSTX money paths (read in full)
**deposit / withdraw-idle**: `stx-amount = floor(ststx-amount · ratio / 1e6)`, fee = `bps · stx-amount`,
`stx-user = stx-amount - fee`, `available >= stx-user`, burn the full token amount, pay `stx-user`.
Floor on payout + full burn ⇒ never pays out more than the tokens are worth. **sound.**

**init-withdraw → withdraw** (the cooldown claim):
```
init:   stx-amount = floor(ststx·ratio/1e6); fee = bps·stx-amount; stx-user = stx-amount - fee
        nft = mint(tx-sender); record {stx-amount, ststx-amount, unlock-burn-height, withdraw-fee}
        reserve.lock-stx-for-withdrawal(stx-user)      ; token transfer sender -> contract
withdraw: owner must be tx-sender; burn-block-height >= unlock
        recompute fee from the *stored* withdraw-fee  (fee changes cannot affect open withdrawals)
        reserve.request-stx-for-withdrawal(stx-user)   ; burn the escrowed tokens ; burn the NFT
```
The same `stx-user` is reserved at init and released at withdraw, the ratio is fixed at init (no ratio risk
over the cooldown), the fee is snapshotted per NFT, and the NFT is burned so an id cannot be replayed.
**sound.**

## One real inconsistency found (Informational)
In `core-stx-v2` **neither** `withdraw-idle` **nor** `withdraw` pays `stx-fee` anywhere — the fee simply stays
in the reserve balance. `core-ststxbtc-v2.withdraw-idle` by contrast pays its fee to the treasury
(`pay-stx-from-idle-ststxbtc stx-fee treasury`). Consequence: the stSTX withdrawal fee is silently retained by
the pool (it raises the ratio for remaining stSTX holders) instead of reaching the treasury. No user loses
more than the advertised fee, no attacker gains, no insolvency — **Informational / accounting-design
inconsistency**, not a payable finding.

## Remaining unread (~1,200 lines)
`rewards-pox5-v1`, `ststxbtc-tracking-v2` + `-data-v2`, `stx-staker-stacking-dao-v2`, `native-pool-v1`,
`native-pool-signer-manager`, `signer-manager-*`, `signer-payout-v1`, `rewards-stx-v2`, `strategy-v6`,
`dao`, plus the token/NFT/trait contracts. These are staking-reward and signer plumbing — the next money-path
surface after the core.
