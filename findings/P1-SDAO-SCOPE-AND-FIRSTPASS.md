# P1 — new live target: StackingDAO (Immunefi) — scope verification + first pass

## Why this target (operator track: Web3/DeFi bug bounty on a live program)
IPOR (S28/S29) and Zest V2 (Z1–Z8) are exhausted. Within the same declared track, the next candidate must be
(a) a **live** program, (b) Clarity — the toolchain is already installed and proven, (c) **small and recent**
code, where an unaudited bug is plausible.

## Scope — OBSERVED from the program page (2026-12-25)
`https://immunefi.com/bug-bounty/stackingdao/scope/`
- Max bounty **$100,000**, live since 2024-02-04, last updated 2026-09-02, **PoC Required**, Arbitration enabled.
- **37 assets in scope**, 15 impacts (Critical: direct theft, permanent freezing, protocol insolvency; High:
  temporary freezing).
- Assets read this pass: `stacking-dao-core-stx-v2`, `stacking-dao-core-ststxbtc-v2`, `stx-reserve-v2`,
  `data-stx-v2`, `ststxbtc-data-v2`, `swap-ststx-ststxbtc-v4` (+ `stbtc-token`, `stbtc-reserve`,
  `data-stbtc-v1`, `data-pools-stbtc-v1`, `signer-admin-v1` still to fetch).

## Deployment freshness — OBSERVED (Hiro contract source API)
| contract | publish height | lines |
|---|---|---|
| ststxbtc-data-v2 | 8,712,008 | 64 |
| stx-reserve-v2 | 8,712,010 | 306 |
| data-stx-v2 | 8,712,012 | 57 |
| stacking-dao-core-ststxbtc-v2 | 8,712,020 | 202 |
| swap-ststx-ststxbtc-v4 | 8,712,023 | 63 |

The whole suite was published in **one batch** (15 blocks apart) — new code, week-old at most. Sources saved
verbatim in `findings/sdao/` (fetched with `?proof=0`, so they are the chain-exact bytes, not the repo).

## Accounting map (first pass)
Reserve vars: `stx-staking`, `stx-for-withdrawals-ststx`, `stx-for-withdrawals-ststxbtc`,
`stx-for-ststxbtc-idle`; invariant target `balance + staking >= withdrawals_ststx + ststxbtc_idle + staking`.

Ratio contract (`data-stx-v2.compute-ratio`):
```
claimed        = max(0, ststxbtc_supply - escrowed_ststxbtc) + withdrawals_ststx
active-backing = max(0, total-stx - claimed)
active-supply  = max(0, ststx_supply - live_escrow)
ratio          = active-backing * 1e6 / active-supply     (floor; *_up variant = ceil)
```

## Checked and found sound (work shown)
1. **Swap round-trip A→B→A is lossless for the user** — `value-v = floor(a·r/1e6)`, then
   `shares = floor(v·1e6/r_up)` with `r_up >= r` ⇒ `shares <= a`. No wei to be gained by cycling.
2. **Both swap legs favour the protocol**: A→B floors `value-v`, B→A divides by the ceil ratio.
3. **`get-stx-available` correctly excludes earmarked STX**: pending stSTXbtc withdrawals stay inside
   `ststxbtc-idle` until paid (init-withdraw does not touch `idle`; `request-stx-for-withdrawal-ststxbtc`
   decrements both `idle` and `withdrawals`), so `balance - (withdrawals_ststx + idle)` never pays out
   STX already promised.
4. **`pay-stx-from-idle` is conservative** (asserts `balance >= amount + withdrawals + idle`, never
   decrements), **`pay-stx-from-idle-ststxbtc` is exact** (asserts `idle >= amount + withdrawals`, then
   `idle -= amount`).
5. **`stacking-dao-core-ststxbtc-v2` is absent from `stx-reserve-v2`'s stSTXbtc escrow list** — worked
   algebraically: before completion `active-backing = total - S - wd`; after (token burned, STX paid out)
   `active-backing = (total-X) - (S-X) - wd`, identical ⇒ **benign**, no ratio jump to arbitrage.

## Open hypotheses for the next pass (ranked)
1. **stSTXbtc `deposit` is 1:1 with no ratio** — `(asserts! (>= stx-amount min-shares-out))` is the only
   user protection; combined with `withdraw-idle`'s 1% fee and `get-stx-for-ststxbtc` being supply-based,
   check whether a deposit→withdraw-idle cycle can be made fee-negative (fee-exempt map is protocol-set only).
2. **`withdraw` splits the fee to `treasury` via a second `request-stx-for-withdrawal-ststxbtc` call** — if
   `stx-fee` > 0 and `withdrawals_ststxbtc` was already decremented by the first call, the second call can
   underflow (`withdraw-fee` is currently `u0` for this core, so latent rather than live).
3. **`unlock-stx-for-ststxbtc` asserts `idle >= amount + withdrawals`** while `withdrawals ⊆ idle` — the
   double-count makes B→A swaps revert whenever any stSTXbtc withdrawal is pending (liveness / griefing via
   a 1-wei `init-withdraw`).
4. `stx-reserve-v2.request-stx-for-staking` / `return-stx-from-staking-split` (lines 215–268) — not yet read;
   they move STX between `staking` and `balance` and are the only place the two ledgers meet.

## Status
First pass only — **no bug claimed**. Nothing here is payable yet; hypotheses 1–4 are the next work items.
Reading is grant-free (public chain source); execution against the deployment still needs an operator grant.
