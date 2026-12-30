# S104 — the DAI stored legs are bit-static across the drift window (M-365 clause refuted), and the 0.424× exit ceiling is a LIQUIDITY wall, not the value check (M-377, M-378)

Tick `s77`, 2026-12-30T02:0xZ (sandbox clock). Stage `post_window_readonly` (grant `G-5c3e21e6a836`
expired 2026-12-25T04:45Z).
**Read-only: `eth_call` / `debug_traceCall` (callTracer) / `eth_getStorageAt` / `eth_getBlockByNumber` only. No transaction, no fork, no gate.**
Head during the tick: 26,740,014. RPC `https://eth.drpc.org` (archive). DAI vault `0x20e934c7…ac44`,
treasury (share owner) `0xed7d74aa…7523`.
Harness: `findings/harness/dai-leg-inventory.py` (new).
Raw: `findings/snapshots/s77-20261230T0203Z/` (`dai-leg-inventory.raw`, `dai-surface-26739610.raw`).

Per-tick watch (`env -u RPC -u NYX_RPC bash findings/harness/standing-watch.sh s77`):

```
WATCH 0x198052e | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0 emerg_not_owner=0
# SUMMARY 24 paused / 52 not-paused of 76 state-changing selectors; 7 not present in impl compare set
WIRING GREEN - every pointer matches the S2/S20 baseline
```

Coverage byte-identical to s65–s76 (stETH 1.035293x, weETH 1.000000x, USDC surplus 708.639481, USDT
898.585890). `pycryptodome` installed first (fifteenth tick in a row).
Per-tick fee read (`RPC=https://eth.drpc.org python3 findings/harness/fee-update-watch.py`): `getWithdrawFee()` =
**10,831,954,427,582,520** unchanged at head 26,740,013 (plateau since the s76 step at 26,739,885), stETH
`idle` bit-identical **2,251,443,348,425,784,830**, `ceil(idle/(1−fee))` = 2,276,097,937,558,129,049 ⇒ fee did
not move, no re-bisect.

## M-377 (OBSERVED, wei-exact) — every stored DAI leg is bit-static across the drift window; the gross(net+fee) flatness is not a transfer between legs

S100/M-365 observed the DAI instant-withdraw bound rise **+4,702,406,656 wei** over 2,010 blocks with `idle`
bit-identical and gross (net + unrealized fee) flat, and **INFERRED**: "instant liquidity rose 4.70e9 wei with
gross flat ⇒ a non-instant market leg fell by the same amount." That clause is falsifiable: inventory every
stored leg at the two S100 pins (26,737,600 / 26,739,610).

`totalAssets() == idle + Σ totalAssetsInMarket + rewardsClaimManager.balanceOf() − unrealizedManagementFee`
closes to **residual 0** at both pins (the rcm term is S97/M-352's missing piece, value
`0x1f8397de…ded0`, not a market). Full non-zero market scan ids 1..64 + 200000..200005:

| pin | idle | totalAssetsInMarket[14] | [200001] | rcm.balanceOf() | fee | totalAssets() |
|---|---|---|---|---|---|---|
| 26,737,600 | 1,075,031,521,067,770,857,853 | 5,348,481,203,547,208,643,421 | 29 | 12,012,063,205,806,181,119 | 1,029,096,246,892,620,614 | 6,434,495,691,573,893,061,808 |
| 26,739,610 | **bit-identical** | **bit-identical** | **bit-identical** | **bit-identical** | 1,078,783,004,101,480,485 | 6,434,446,004,816,684,201,937 |
| **Δ (2010 blk)** | **0** | **0** | **0** | **0** | **+49,686,757,208,859,871** | **−49,686,757,208,859,871** |

- OBSERVED: **every stored leg (idle, market 14, market 200001, rcm) has delta exactly 0** over the window. The
  only mover is the fee, and `Δ totalAssets = −Δ fee` exactly. (The harness prints
  `any stored leg non-zero delta? False`.)
- OBSERVED: therefore **no non-instant market leg fell by 4.70e9 wei**. M-365's INFERRED clause is **refuted**:
  the vault's booked market accounting is static across the window, so the `+4.70e9` rise in the instant-withdraw
  bound cannot be a booked shift between a rising instant leg and a falling non-instant leg.
- INFERRED: the bound rise is **live/unbooked** — the instant-withdraw fuse reads the market's live balance,
  which accrues per block without touching `totalAssetsInMarket` (the same "getter lags the check" class as
  S101/M-370 and S102/M-373). This closes queued item (a) with a measured fact rather than a fitted term.
- No payability change: nothing third-party-extractable moves on a successful withdrawal (fair value, S28 §4).

## M-378 (OBSERVED) — DAI has TWO walls; the 0.424× ceiling is the DAI token running out, and the value check sits at ~1.0002× public maxWithdraw

The 0.424× ceiling (S101/M-370: DAI "liquidity-bound below the claim") is attributed by decoding the revert at
the boundary and at an oversized request:

- **Value wall** — `debug_traceCall` of `withdraw(3·maxWithdraw)` reverts `0xfe9cceec` =
  `ERC4626ExceededMaxWithdraw(address,uint256,uint256)` with inside `maxAssets`:
  - pin 26,737,600: public `maxWithdraw` 6,214,607,988,601,691,449,844 → inside **6,215,845,528,485,228,221,250** (slack **+1,237,539,883,536,771,406** wei, ratio **1.000199**)
  - pin 26,739,610: public `maxWithdraw` 6,214,559,999,803,022,697,609 → inside **6,215,824,081,210,901,779,513** (slack **+1,264,081,407,879,081,904** wei, ratio **1.000203**)

  This is the **same shape** measured on USDC/USDT (M-371..M-373): `withdraw` refreshes the markets before the
  check, so it pays ~0.02 % above the public `maxWithdraw` = the unbooked accrual. DAI reproduces it.

- **Liquidity wall** — bisecting the actual payable amount (from = treasury, the share owner) reproduces S100's
  two bounds exactly, and one wei above **does not** hit `0xfe9cceec`; it reverts with the DAI token's own error:
  - `withdraw(bound−1)=True  withdraw(bound)=True  withdraw(bound+1)=False  reason=execution reverted: Dai/insufficient-balance`
  - at both pins, `bound` = 2,634,863,864,092,645,476,517 (26,737,600) and 2,634,863,864,097,347,883,173 (26,739,610) = S100/M-363's values.
  The trace of `withdraw(bound+1)` fails deep in the market drain (`to 0xbbbb…bb` selector `0x5c2bea49`, then DAI
  `transfer 0xa9059cbb` → `Dai/insufficient-balance`), not at the ERC-4626 check.

- OBSERVED: the 0.424× exit ceiling is a **genuine liquidity wall** (idle + what the instant fuses can pull from
  the market before the DAI token runs short), **not** the ERC-4626 value check, which sits far higher at
  ~6,215.8 DAI. This corroborates S101/M-370's `liquidity-bound below the claim` taxonomy and dates M-363's
  smooth +2.34e6 wei/block slope to live market accrual (the bound is the live fuse capacity, not booked value).
- INFERRED: the `Dai/insufficient-balance` at `bound+1` is the DAI token being short during
  `_withdrawFromMarkets`, i.e. the vault cannot assemble `bound+1` DAI from idle + the instant withdrawal fuses
  in one call. Non-extractable, fair value on any successful withdrawal ⇒ **NOT PAYABLE**.

## Verdict

OBSERVED: watch green; fee plateaud; the DAI stored legs are bit-static across the drift window (M-365's
"a non-instant leg fell" clause is refuted, closing S100 item (a)); and the 0.424× ceiling is a liquidity wall
(`Dai/insufficient-balance`) while the ERC-4626 value check pays ~1.0002× public `maxWithdraw` at ~6,215.8 DAI.
Verdict unchanged: **NOT PAYABLE** (S28 stands). No finding candidate opened.

## METHOD (binding, extends the set)

- **(67)** A "leg fell to offset a leg that rose" inference is only valid if the legs are **read at both ends** —
  here all stored legs (idle, Σ markets, rcm) are bit-identical, so the offsetting-fall was an artefact of the
  gross(net+fee) identity, not a booked transfer (M-377).
- **(68)** Attribute an exit ceiling by decoding the **boundary revert**, not by assuming which check binds:
  `Dai/insufficient-balance` at `bound+1` vs `0xfe9cceec` at an oversized request separates the liquidity wall
  from the value wall in two calls (M-378; extends S102/M-371's decode-the-revert rule to the liquidity side).
