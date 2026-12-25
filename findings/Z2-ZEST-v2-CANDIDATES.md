# Zest V2 — candidate issues after the second pass (2026-12-25)

Status: **none of these is a confirmed payable finding yet.** Each is a source-level observation with a
stated impact and the experiment that would confirm or kill it. Nothing was executed against a live
deployment.

## C1 — `calc-liq-factor-exp` truncates non-integer exponents above 1.0  (Low / math)
`v0-8-market.clar`:
```clarity
(if (> exp BPS)
    (/ (pow factor (/ exp BPS)) (pow BPS (- (/ exp BPS) u1)))
    (sqrti (* factor BPS)))
```
`(/ exp BPS)` is integer division, so an exponent of `1.5 * BPS` is treated as `1.0`, and `2.9 * BPS` as
`2.0`. The liquidation curve therefore deviates from its configured shape for any non-integer exponent
> 1 (penalty under-charged on the near-liquidation boundary). Impact: mispriced liquidation bonus, not a
direct loss of funds. Confirm by comparing the configured `LIQ-CURVE-EXP` on-chain with the intended
curve; fix = fixed-point exponentiation.

## C2 — the `MAX-LIQUIDATION-AMOUNT` sentinel cannot be used  (Low / DoS on the keeper path)
`MAX-LIQUIDATION-AMOUNT = 2^128 - 1` is defined as "liquidate everything", but `process-debt-asset` does
`(normalize (* debt-amount debt-price) debt-decimals false)`. With `debt-amount = 2^128-1` and any price
> 1 the `(* ...)` overflows the 128-bit `uint` and aborts the transaction, so a keeper passing the
sentinel can never liquidate. Confirm with a `clarinet test` that calls `liquidate` with the constant.

## C3 — `calc-liq-factor` divides by a configurable difference with no guard  (Low / panic)
```clarity
(min BPS (div-bps-down (- ltv-curr ltv-liq-partial) (- ltv-liq-full ltv-liq-partial)))
```
If an egroup is configured with `LTV-LIQ-FULL == LTV-LIQ-PARTIAL`, every liquidation of that group
panics (`DivisionByZero`), and if `LTV-LIQ-FULL < LTV-LIQ-PARTIAL` the subtraction underflows. Both are
configuration errors, but the contract validates neither at `set-egroup` time.

## Dismissed after checking (no bug)
- **Reserve-share minting divisor** (`v0-vault-usdc.clar`): cannot reach zero, formula is the correct
  dilution-neutral mint (see Z1).
- **Disabled-asset debt escaping health checks**: `v0-market-vault.get-position` filters *collateral* by
  the enabled mask but computes debt with `MAX-U128`, so debt always counts. The suspected
  "withdraw collateral while debt is invisible" path does not exist.
- **Fake FT / third-party position control**: registry lookup by `(contract-of ft)` plus
  `contract-caller == tx-sender` assertions close both.
- **Liquidating a healthy position**: `asserts! (>= current-ltv ltv-liq-partial) ERR-HEALTHY`.

## Next experiments (in order)
1. `clarinet test` for C2 (deterministic, minutes).
2. Read the deployed egroup config for C1/C3 (`get-egroup` on mainnet) — needs a grant for network access.
3. Move to the strategy-vault engine (`zv-engine-stbtc-0`, 19 panics) — the least-audited module.
