# Zest Protocol V2 — first-pass static audit (2026-12-25)

Target: `Zest-Protocol/zest-v2-contracts` @ `main` (public, cloned to
`/workspace/kali/opt/work/zest-v2`, 77 `.clar` files). Read-only analysis; no live deployment touched.

## Toolchain (installed and working)
- `clarinet 4.3.0` — installed from the GitHub binary release
  (`clarinet-linux-x64-glibc.tar.gz`; the npm package `@hirosystems/clarinet` **does not exist** — `E404`).
- `clarinet check` on `local-testing/`: **53 contracts checked, 0 errors, 474 warnings** (all
  `warning[panic]` on `unwrap-panic` / `unwrap-err-panic`).

## Panic surface (measured)
| contract | `unwrap-panic` count |
|---|---|
| `utility/v0-5-data.clar` | 157 |
| `strategy-vault/zv-engine-stbtc-0.clar` | 19 |
| `market/v0-8-market.clar` | 16 |
| `registry/v0-egroup.clar` | 15 |
| `registry/v0-assets.clar` | 7 |
| `market/v0-market-vault.clar` | 7 |

## Source observations (OBSERVED)
1. **Token identity is validated**: `collateral-add` / `collateral-remove` / `borrow` / `liquidate` all do
   `(try! (get-asset (contract-of ft)))` against the registry, so a caller-supplied fake `<ft-trait>`
   cannot be used as collateral or debt.
2. **No third-party position control**: every entry point asserts `(is-eq contract-caller tx-sender)`, so
   a position can only be operated by its owner (no griefing by proxy calls).
3. **Liquidation is properly gated**: `(asserts! (>= current-ltv ltv-liq-partial) ERR-HEALTHY)` plus a
   same-block borrow guard (`ERR-LIQUIDATION-BORROW-SAME-BLOCK`) and a slippage floor
   (`ERR-SLIPPAGE`). Partial repayment, remaining-debt recomputation and bad-debt socialization are all
   present — no "liquidate a healthy borrower" path found in this pass.
4. **Rounding helpers are correct by construction**:
   `mul-div-up (x y z) = (/ (+ (* x y) (- z u1)) z)`, `div-up (x y) = (/ (+ x (- y u1)) y)`,
   with explicit `-down` variants. Every call site inspected so far uses the direction that favours the
   protocol (debt ↑, collateral ↓).
5. **Share pricing** (`v0-vault-usdc.clar`): `convert-to-shares` → `mul-div-down`, `convert-to-assets` →
   `mul-div-down`, with a zero-supply branch — standard, no first-depositor shortcut visible in the
   read-only preview functions.

## Next hypotheses (ranked, each testable with `clarinet test`)
1. ~~**Reserve-share minting under a near-empty vault**~~ — **CHECKED, dismissed.** The divisor
   `(- ta-preview reserve-inc)` cannot reach zero: `ta-preview` already includes the accrued interest, and
   `reserve-inc = interest * fee-reserve / BPS` with `fee-reserve < BPS`, so `reserve-inc < interest <= ta`.
   The formula `x = reserve-inc * S / (ta - reserve-inc)` is the algebraically correct dilution-neutral
   mint (post-mint, `x/(S+x) * ta = reserve-inc`). No bug.
2. **Liquidation `coll-final` when `scaled-to-remove = curr-scaled`** — proportional seizure
   `mul-div-down coll-actual scaled-to-remove scaled-debt`; verify no path seizes 100 % of collateral while
   leaving debt (or vice versa).
3. **`remaining-debt-to-repay` recomputation** uses `liq-penalty-max` while the actual penalty is
   `liq-penalty` — check the direction of the resulting bad-debt socialization.

## Blocker (unchanged)
A *payable* finding requires reproducing any of the above against the live deployment, which needs an
operator grant scoped to the program's contracts. The local audit continues without it.
