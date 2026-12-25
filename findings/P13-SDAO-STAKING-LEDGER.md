# P13 — StackingDAO: the two staking-ledger paths (the only place `balance` and `stx-staking` meet)

Invariant under test: `get-total-stx = balance + stx-staking`, with
`balance >= stx-for-withdrawals-ststx + stx-for-ststxbtc-idle`. Both functions are protocol-only
(`check-is-protocol` + `check-is-enabled`), so the question is internal consistency, not attacker access.

## `request-stx-for-staking(ststx-amount, ststxbtc-amount)` — out to the stacker
```
ststx-amount   > 0 => balance >= ststx-amount   + withdrawals_ststx + idle     ERR_RESERVED
ststxbtc-amount> 0 => idle    >= ststxbtc-amount + withdrawals_ststxbtc        ERR_RESERVED
idle    -= ststxbtc-amount
staking += (ststx-amount + ststxbtc-amount)
transfer (ststx-amount + ststxbtc-amount) contract -> receiver (= contract-caller)
```
**Sound**: the STX leaving the balance is exactly the STX added to `staking`, so `total-stx` is unchanged; the
stSTX side is checked against the free balance and the stSTXbtc side against `idle` net of pending
withdrawals, so neither earmark is spent twice.

## `return-stx-from-staking-split(ststx-amount, ststxbtc-amount)` — back from the stacker
```
earmark          = get-stx-for-ststxbtc          (supply - escrowed, i.e. the stSTXbtc liability)
staked-ststxbtc  = max(0, earmark - idle)        (the part of that liability currently staked)
staked-ststx     = max(0, staking - staked-ststxbtc)
require staked-ststxbtc >= ststxbtc-amount       ERR_RESERVED
require staked-ststx    >= ststx-amount          ERR_RESERVED
idle += ststxbtc-amount ; staking -= (ststx-amount + ststxbtc-amount)
tx-sender transfers (ststx-amount + ststxbtc-amount) -> contract
```
**Sound**: the two `require`s cap each side by its own staked share, so the split cannot return stSTX's stake
as stSTXbtc's or vice versa. Because `staked-ststx = staking - staked-ststxbtc` whenever the subtraction is
positive, the later `staking -= (ststx-amount + ststxbtc-amount)` cannot underflow once both requires pass; and
if the split were mis-computed, Clarity's checked subtraction aborts the whole transaction atomically — no
partial state.

## `return-stx-from-stacking(stx-amount)` — the unsplit variant
`staking -= stx-amount ; tx-sender -> contract stx-amount`. No `requires`: the protocol can only *add* STX to
the reserve here (the transfer is inbound), and an underflow on `staking` aborts the transaction. The only
effect is that the reserve's `staking` figure could be reduced below the true staked amount if the protocol
mis-reports — a protocol-side accounting matter, not an attacker path.

## Verdict
Neither ledger path is reachable by an attacker (both require `dao check-is-protocol`), and both preserve
`balance + staking` and the two earmarks. **No inconsistency found.** StackingDAO's accounting model is
internally coherent across the four surfaces read so far: reserve (P1), ratio (P1), swap (P1), staking split
(this pass).
