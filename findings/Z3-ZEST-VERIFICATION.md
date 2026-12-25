# Zest V2 — verification round: 1 confirmed, 2 dismissed, 3 new observations (2026-12-25)

Toolchain: `clarinet 4.3.0` (GitHub binary, now persisted at `/workspace/kali/opt/work/bin/clarinet`,
symlinked to `/usr/local/bin`; the container restart at 15:00Z had wiped the first install).

## C2 — CONFIRMED (Low): `MAX-LIQUIDATION-AMOUNT` overflows before any cap
`v0-8-market.clar` line ~73 defines `MAX-LIQUIDATION-AMOUNT u340282366920938463463374607431768211455`
as the "liquidate everything" sentinel, but the first arithmetic in `process-debt-asset` is

```clarity
(debt-usd (normalize (* debt-amount debt-price) debt-decimals false))
```

and `debt-amount` is the caller-supplied argument, unmodified. Prices carry 8 decimals
(`normalize-pyth`: `adj = expo + 8`), so any real price is >= 1e8 and `2^128-1 * 1e8` overflows the
128-bit `uint`; Clarity aborts the whole transaction.

**PoC (executed, transcript in `findings/evidence/`)** — `clarinet console` on a probe contract that
reproduces the exact expression:
```
(contract-call? .probe bounded-with-usdc-price)   ;; 1e21 * 1e8  -> u100000000000000000000000000000  (ok)
(contract-call? .probe sentinel-with-usdc-price)  ;; (2^128-1) * 1e8 -> Runtime(ArithmeticOverflow)
```
Also reproduced with the generic `MAX * 6e10`. Consequence: a keeper that passes the contract's own
sentinel — the natural way to write "liquidate all" — always reverts. Impact is a broken documented
interface, not a loss of funds: **Low / Informational**.

## C1 — DISMISSED: the exponent truncation cannot occur with an allowed config
`v0-8-market.clar` does `/ exp BPS` (integer), but `registry/egroup.clar`
`serialize-and-validate-input` rejects any registration whose curve exponent is not one of
`u5000`, `BPS`, or a multiple of `BPS`:
```clarity
(or (is-eq LIQ-CURVE-EXP u5000) (is-eq LIQ-CURVE-EXP BPS) (is-eq (mod LIQ-CURVE-EXP BPS) u0))
```
For every allowed value `(/ exp BPS)` is exact (u5000 takes the `sqrti` branch), so the curve is
computed as configured. No bug.

## C3 — DISMISSED: the divisor is forced to be strictly positive
Same validation block:
```clarity
(< LTV-BORROW LTV-LIQ-PARTIAL) (< LTV-LIQ-PARTIAL LTV-LIQ-FULL) (< LTV-LIQ-FULL BPS)
```
`LTV-LIQ-FULL > LTV-LIQ-PARTIAL` is enforced at registration, so `calc-liq-factor`'s denominator cannot
be zero and the subtraction cannot underflow. No bug.

## New observations (not payable, recorded for the report)
- **E1 — `zv-engine-stbtc-0.initialize` is unauthenticated.** It only asserts `supply == 0`, so during the
  deployment window anyone holding `DEAD_SHARES` of the real collateral can call it first, mint
  `DEAD-SHARES` to `NULL-ADDRESS` and permanently block the legitimate initialization
  (`ERR-ALREADY-INIT`). Junk tokens are rejected by `transfer-collateral-in`
  (`ERR-WRONG-TOKEN`). Not exploitable on a live, already-initialized vault → Informational.
- **E2 — `zv-engine.redeem` has no owner check**, but it pays `transfer-collateral-out ... user` where
  `user` is the claim owner, so it is a permissionless poke, not theft. Informational.
- **E3 — the exit fee is never moved to the treasury**: `fund-claim` records `assets` and `fee`, `redeem`
  pays `assets - fee` and decrements the liability by the same net amount, so the fee stays inside the
  state contract and is re-counted as NAV for the remaining shareholders. Informational (fee is
  redistributed instead of collected).

## Where the remaining risk is
`zv-state-stbtc-0` + `zv-ops-stbtc-0` (accounting state and operations) and `v0-vault-*` liquidation
paths have not been walked line by line yet; `zv-engine`'s NAV math (`compute-gross-nav`, ratio
normalization, `unwrap-panic` on external calls) is the next target: a NAV mispricing is the only
remaining path to something payable here.
