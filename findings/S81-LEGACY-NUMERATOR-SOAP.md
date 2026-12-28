# S81 — the "third term" is SOAP: `N = GLPB − soap`, so the legacy era's numerator is measurable

Tick `s54` · 2026-12-28T06:05Z sandbox clock · stage `post_window_readonly` · **READ-ONLY**
(`eth_call` / `eth_getBlockByNumber` / `eth_getStorageAt` / `eth_getCode` only; no transaction, no fork,
no gate op, no grant action). Head at start `26,726,922` (`0x197d20a`, drpc = publicnode), head at end
`26,727,236` (`0x197d244`). New harness `findings/harness/legacy-numerator-soap.py` (+
`legacy-numerator-slot.py`, the raw-slot scan that produced the negative that pointed here).
Raw: `findings/snapshots/legacy-n-slot-20261228T0605Z/`.

Work item (procedure rank a): S80/M-281 left the engagement's only *era-level* blank — *"every rate getter
reverts in the legacy era ⇒ legacy `N` unobtainable ⇒ identity band and payability UNKNOWN for the 156
legacy stETH closes."* This tick (1) shows that claim rests on selector absence, not on era state,
(2) recovers the lens formula from verified source and **reproduces the deployed rate to the wei**, and
(3) measures `N` for the whole legacy era, including the two-column test over all 156 legacy closes.

Conventions: `N = ipstETH.totalSupply() * router.getIpTokenExchangeRate(stETH) / 1e18`,
`GLPB = AmmTreasuryEth.getLiquidityPoolBalance()`, `gap = GLPB − N` (S79 sign), and
`overclaim_ppm = −gap·1e6/N` (positive = the lens rate is **above** `GLPB/supply`, i.e. a redeemer is paid
more than the treasury's measured balance per share).

Commands (verbatim):

```bash
# M-284/M-285  formula + ABDK-quad port, positive control at head-era pins (lens answers there)
python3 findings/harness/legacy-numerator-soap.py soap 26726900 24830000

# M-286  the S79 label set re-derived from the formula (7 era stETH closes)
python3 findings/harness/legacy-numerator-soap.py band 23966779 24066887 24067059 24598197 \
        24820225 24848437 24848568

# M-287  legacy pins where the lens reverts IPOR_017 but both SOAP inputs answer
python3 findings/harness/legacy-numerator-soap.py band 18838568 23000000 23000001 23782000 23780000

# M-288  two-column book/identity test over the 156 legacy stETH closes (S80/M-279 list)
NYX_OUT=findings/snapshots/legacy-n-slot-20261228T0605Z/two-column-156.txt \
  python3 findings/harness/legacy-numerator-soap.py closes \
  findings/snapshots/legacy-n-slot-20261228T0605Z/legacy-steth-closes.txt
```

---

## M-284 (OBSERVED, source) — the deployed lens is `N = GLPB − soap`, so the S79 "gap" **is** the SOAP

`AmmPoolsLensBaseV1` = `0xce96800a16791d68ee96706915ead714d67db70d` (the router delegatecalls it for
`getIpTokenExchangeRate`), Sourcify **full match**, solc `0.8.26`, optimizer 200, evm `paris`:

```solidity
uint256 liquidityPoolBalance = IAmmTreasuryBaseV1(assetLensData.ammTreasury).getLiquidityPoolBalance();
return model.getExchangeRate(liquidityPoolBalance);          // AmmLib.getExchangeRate(model, lp)

// AmmLib.getExchangeRate(model, liquidityPoolBalance):
(, , int256 soap) = getSoap(model);
int256 balance = liquidityPoolBalance.toInt256() - soap;      // require(balance >= 0)
return IporMath.division(balance.toUint256() * 1e18, ipToken.totalSupply());
```

with `soap = soapPayFixed + soapReceiveFixed` from `SoapIndicatorLogic` over
`IAmmStorage(ammStorage).getSoapIndicators()` and `IIporOracle.calculateAccruedIbtPrice(asset, timestamp)`:

```
soapPayFixed     = div(totalIbtQuantity·ibtPrice, 1e18) − (totalNotional + hyp)
soapReceiveFixed = (totalNotional + hyp) − div(totalIbtQuantity·ibtPrice, 1e18)
hyp              = hypCum + (totalNotional+hypCum)·(e^(avgRate·(ts−rebalanceTs)/YEAR) − 1)
```

`div` = `IporMath.division` = `(x + y/2)/y`; the exponential is `ABDKMathQuad` (128-bit quad) via
`InterestRates`, and `_toQuadruplePrecision` bumps the numerator by 1 wei when `number % decimals > 0`.

**INFERRED (structural):** `gap = GLPB − N = soap` *identically*. The rate is **not stored anywhere** — it
is re-derived on every call. That dissolves S76/M-265's "carried vs written" dichotomy: what looked like
"`N` carried" is `soap` persisting between closes, and "`N` written" is `soap` returning to ~0.

## M-285 (OBSERVED) — the port reproduces the deployed rate **to the wei** (positive control)

`legacy-numerator-soap.py` ports ABDK `mul`/`div`/`exp`/`pow_2`/`fromUInt`/`toUInt` (the `pow_2` table is
126 `(mask, multiplier)` pairs extracted from the library source), then the two protocol formulas above.

| pin | book | `soap` (port) | `N` port | `rate` port | `rate` lens | Δrate |
|---|---|---|---|---|---|---|
| 26,726,900 | `(0,0,0,0)` | 0 | 30,354,311,802,793,234,733 | 1,163,006,689,855,068,475 | same | **0 (MATCH)** |
| 24,830,000 | `(0.45,450,0,0)` | −43,875,020,232,549,938 | 204,844,490,141,629,348,925 | 1,113,487,305,065,702,942 | same | **0 (MATCH)** |

The second row is the decisive one: a live book, `soap ≈ −4.39e16` (0.21 % of `N`), and the port still lands
on the deployed rate exactly. `dN = 83` wei is only the `N = supply·rate/1e18` truncation, not an error.

## M-286 (OBSERVED) — the S79 label set is **exactly** the SOAP term (7/7)

| block | book | `soap` = port gap | S79 label | S79 recorded gap |
|---|---|---|---|---|
| 23,966,779 | `(0,0,1.18187,854.72)` | +26,667,953,497,565,446 | stale | +26,667,953,497,565,445 |
| 24,066,887 | `(0,0,0.654286,327.14)` | +12,682,311,954,320,154 | stale | +12,682,311,954,320,072 |
| 24,067,059 | `(0,0,0,0)` | **0** | tight | +10 (rounding only) |
| 24,598,197 | `(0,0,0,0)` | **0** | tight | −80 (rounding only) |
| 24,820,225 | `(0.45,450,0,0)` | −40,176,341,060,056,108 | stale | −40,176,341,060,056,188 |
| 24,848,437 | `(0.25,250,0,0)` | −29,534,690,200,532,172 | stale | −29,534,690,200,532,226 |
| 24,848,568 | `(0,0,0,0)` | **0** | tight | −89 (rounding only) |

Every "tight" close has an empty book **and** `soap = 0`; every "stale" close has `soap ≠ 0` and matches the
recorded gap to within the 26-wei rate unit. So S52/S79's empirical rule ("the rate snaps when the open-swap
book empties") is a **consequence**: an empty book zeroes the SOAP indicators, and `soap = 0 ⇒ N = GLPB`.

## M-287 (OBSERVED, correction) — "legacy `N` unobtainable" is **WITHDRAWN**: it was selector absence

The deployed storage impl `0x95257efe3ab9d36969d0014553eafcdca594a281` (`AmmStorageBaseV1`, Sourcify full
match, solc `0.8.20`) exposes **26** functions. `getAccruedBalance`, `getExchangeRate`,
`getCurrentExchangeRate`, `getAsset`, `getIpToken`, `getTreasury`, `getLiquidityPool`,
`getTotalCollateralPayFixed`, `getTotalCollateralReceiveFixed`, `getVault`, `getAccrual`,
`getLastUpdateTimestamp`, `getAccrualIndex` are **not among them** — they revert with empty data **at head
too** (battery at 26,726,900 / 24,830,000 / 23,000,000, `getter-battery.txt`). S80/M-281 read those reverts as
era evidence; they are an ABI mismatch.

Both inputs the lens actually needs **answer at legacy pins**:

| pin | `soap` (port) | `ibtPrice` | `GLPB` | `N` (port) | `rate` |
|---|---|---|---|---|---|
| 18,838,568 | +114,948,888,476,765,989 (pf +24,244,077,206,290,040 / rf +90,704,811,270,475,949) | 1,151,052,854,047,007,201 | 1,869.485867212579298577 | 1,869.370918324102532588 | 1.009016241010988795 |
| 23,000,000 | −46,702,022,992,864,745 (pf 0 / rf −46,702,022,992,864,745) | 1,209,217,701,500,493,355 | 265.662145277302566262 | 265.708847300295431007 | 1.074328637402127530 |
| 23,782,000 | +254,567,550,956,522,280 (pf 0 / rf +254,567,550,956,522,280) | 1,218,974,949,004,709,248 | 225.514937055999475065 | 225.260369505042952785 | 1.084725040436646932 |

Adjacent blocks 23,000,000 → 23,000,001 move `soap` by `−237,230,551,488` while `GLPB` and `supply` are
byte-identical — the S77/M-254 "drift scale" (1e11 wad/block) reproduced from the formula, in the legacy era.

**The legacy era's `N` is therefore measurable, and the lens' `IPOR_017` (`ASSET_NOT_SUPPORTED`) revert is a
router-side asset-registration gap, not missing state.**

## M-288 (OBSERVED) — two-column book/identity test over the **156** legacy stETH closes

All 156 blocks from S80/M-279's classified list (`legacy-steth-closes.txt`); 154 in the first pass, the two
lost to HTTP 429 re-measured separately ⇒ **156/156 measured**.

| statistic | value |
|---|---|
| closes with an **empty** book after the close | **0 / 156** |
| closes with `soap == 0` (identity band) | **0 / 156** |
| overpay direction (`soap < 0`, rate above `GLPB/supply`) | 97 / 156 |
| underpay direction (`soap > 0`) | 57 / 156 |
| max overpay | **+5,350 ppm** @ 19,468,269 (`soap = −2.6086 stETH`, `N = 487.553 stETH`) |
| max underpay | **−17,342 ppm** @ 19,305,610 (`soap = +11.9201 stETH`, `N = 687.373 stETH`) |
| \|ppm\| p50 / p90 / p99 / max | 957 / 6,041 / 16,754 / 17,342 |
| closes with \|ppm\| > 5,000 (the 0.5 % redeem fee) | **16 / 156**, of which **1** in the overpay direction |
| `N` range across closes | 225.21 … 1,869.37 stETH |

The legacy book is the reason: notional reaches 12,454 stETH against a 1,869 stETH pool (S80/M-281), so
`soap` reaches ±1.7 % of `N` — 1-2 orders above the head era's 214 ppm ceiling.

## M-289 (INFERRED) — payability: unchanged verdict, with an era-corrected bound

`gap` is not a lens defect: the port is wei-exact, so `N = GLPB − soap` is what the code intends, and the
`>5,000 ppm` cases are the pool's own SOAP **liability** (positive `soap`) or **receivable** (negative `soap`)
being marked into the LP claim — not a redeemer being overpaid relative to the protocol's own accounting.
Two limits keep it out of payable territory even so:

1. The single overpay-direction close above the fee (+5,350 ppm) is worth ≈ **35 ppm net** after the 0.5 %
   redeem fee — 0.0035 % of a position, in a window that closed in 2023, and closes are signer-gated while
   `openSwap*` is paused (`IPOR_012`).
2. Withdrawals are gated by idle treasury liquidity (S4/S6/S24), so a NAV-marked receivable cannot be
   converted to cash at will.

**Correction to S79/M-278's "23x margin":** that 214 ppm worst-case and its 23x headroom hold only for
`[24,926,190 → head]`. Era-wide (from the router's birth at 18,307,251) the SOAP term exceeds the 0.5 % fee at
16 of 156 stETH closes, with a 3.5x worst case in the underpay direction. `S28 verdict unchanged: no payable
candidate.`

## Method rules added

8. **A derived quantity is not unobtainable because the getter that exposes it reverts.** Read the verified
   source of the *exposing* contract, decompose the getter into its inputs, and call the inputs directly —
   here `getSoapIndicators()` + `calculateAccruedIbtPrice()`, both alive in an era whose lens reverts.
9. **Test a "selector reverts" claim against the implementation ABI at a pin where the answer is known.**
   13 of 17 selectors in S80/M-281's battery revert at head too; they were never on the deployed impl.
10. **A wei-exact reproduction is the strongest available proof of a formula** — stronger than matching a
    label set. Port the fixed-point library, reproduce the on-chain value at a pin where the getter answers,
    then apply the port where it does not.
11. **`eth_blockNumber` is not a head pin.** drpc answered `0x197d20a` while its archive layer returned
    `-32000 "header not found"` for `0x197d1ff`; a pin is valid only when a real call at it succeeds.

---

## Next (s55), in order

1. **Re-run the two-column test with `soap` deltas** at the 156 legacy closes: `Δsoap` vs `ΔGLPB` separates
   "the close moved the balance" from "the close moved the indicators", the legacy-era version of S79's
   carried-vs-written question — now answerable without any ambiguity.
2. Attribute the 21 unknown-selector legacy rows (`0x1b3fbad4`, `0xf41ee124`, `0x6d19dd64`) and the
   Safe/ERC-20-nested rows; finish the per-window census retry so 156 becomes exact-and-closed.
3. Check whether the +5,350 ppm close (19,468,269) is reachable by an *existing* LP at that block: the idle
   liquidity at that pin versus the SOAP receivable — the only remaining payability question this era has.
