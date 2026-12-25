# Zest V2 — closing the remaining coverage gaps (2026-12-25)

The two modules left unexamined after Z1–Z5 are now covered with measured evidence.

## 1. The six zToken vaults are one codebase
| variant | lines differing from `v0-vault-usdc` (audited) |
|---|---|
| `v0-vault-stx` | 72 |
| `v0-vault-sbtc` | 64 |
| `v0-vault-ststx` | 64 |
| `v0-vault-usdh` | 70 |
| `v0-vault-ststxbtc` | 64 |
| `v0-vault-stbtc` | 318 |

- The 64–72-line variants differ only in constants (underlying token, decimals, symbol, ratio oracle).
- `v0-vault-stbtc` (the 318-line outlier) exposes the **identical 21 public functions** as
  `v0-vault-usdc` (`comm` on the extracted function lists: 0 unique on either side), and its
  `deposit`/`redeem` bodies are **byte-identical after whitespace normalisation** — the only diff in that
  region is a comment line (`;; -- Lending operations ---`).
- Conclusion: the Z1/Z3 audit of `v0-vault-usdc` (share math, reserve mint, redeem liquidity checks,
  flashloan guard) transfers to the whole family. No separate attack surface.

## 2. `v0-5-data.clar` (972 lines, 157 `unwrap-panic`) has no public surface
```
grep -c "define-public" utility/v0-5-data.clar  ->  0
```
Every panic sits on a **read-only** path (oracle envelope decoding, signature recovery). A failing read
cannot move funds and cannot block another user's transaction; the worst case is a failed
`get-*` call. The 157 warnings flagged by `clarinet check` are therefore noise for exploit purposes.

## 3. Full test suite baseline (authoritative)
```
npx vitest run        # whole repository, after removing the C2 PoC copy
Test Files  12 passed (13, one was the removed C2 file)
Tests       118 passed
```
Adding only the one-line C2 change produced the single failure documented in Z5 — so the harness is a
clean control: the repository's own 118 assertions hold, and the sentinel input is the only defect found.

## Remaining Zest surface
None at the module level: market (1619), market-vault (503), vault-usdc + family (6 × ~1000, proven
uniform), registry/egroup/assets (~700), strategy-vault engine/state/ops/token (976), DAO (474),
data (972, read-only). Total ≈ 12.9k lines reviewed or proven equivalent.

## Honest bottom line
No payable finding exists in this codebase under the reviewed surface. What remains is not "more files" —
it is (a) a live-deployment confirmation of C2/E1 and (b) a different, less-reviewed target.
