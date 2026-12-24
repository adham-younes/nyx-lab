# S2 — FINDINGS / MEASUREMENTS (IPOR, Immunefi)

All numbers below are OBSERVED from live mainnet reads via
`findings/harness/invariant-probe.sh` and `fork-snapshot.sh`
(RPC `ethereum-rpc.publicnode.com`, block 26702930 for the fork snapshot; invariant
probe at `latest` ≈ 26702930+). No transactions sent. Read-only.

## Status: no payable finding yet

## M-001 — Accounting identity holds, pools run a small POSITIVE surplus (not a vuln)

Invariant probed:
```
assets      = token.balanceOf(AmmTreasury) + balanceOfAmmTreasuryInAssetManagement(asset)
liabilities = totalCollateralPayFixed + totalCollateralReceiveFixed + liquidityPool
              + iporPublicationFee + treasuryBucket
delta       = assets - liabilities
```
| pool | assets (wad) | liabilities (wad) | delta | verdict |
|---|---|---|---|---|
| USDC | 93,285.688302 | 93,280.672983805012560127 | **+5.015318194987439873** | surplus (pool-favorable) |
| USDT | 17,951.455029 | 17,948.430024221559830288 | **+3.025004778440169712** | surplus (pool-favorable) |
| weETH | UNMEASURED | UNMEASURED | — | see M-002 |

Supporting OBSERVED values (USDC): treasury token balance 2,750.208094; AM balance
90,535.480208 (== stored `vault` bucket exactly, so vault bookkeeping is in sync);
accrued `liquidityPool` 92,577.04882072671768308 vs stored 91,357.97157572671768308
(1,219.077245 unbooked accrual = expected interest-to-date, not a discrepancy);
`iporPublicationFee` 380.0; `treasury` bucket 323.624163078294877047;
`lastSwapId` 1,378 (pool is actively used).

INFERRED: delta > 0 in both live pools means no unbacked LP/swap claims exist at this
block; the residue is pool-favorable and consistent with rounding dust accumulated over
1,378 / 463 swaps. It is **not** reportable: no loss of funds, no protocol insolvency.
The sign matters — a *negative* delta is the condition worth hunting; this probe is now
the standing invariant for every future tick (cheap, one command, exact).

## M-002 — weETH pool is NOT wired to the in-scope router (scope fact, not a vuln)

OBSERVED:
- `IporProtocolRouter(0x16d1…26fd).getAmmPoolsLensConfiguration(weETH)` → revert `IPOR_017`
- `IporProtocolRouter(…).getAmmBalance(weETH)` → revert `IPOR_017`
- `AmmTreasuryWeEth(0xcC2f…4196).getConfiguration()` → revert, empty data (v2003 shape differs)
- `AmmStorageWeEth(0x77Fe…e3b5)`: `getVersion()=2001`, `getLastSwapId()=0`,
  `getBalance()=(0,0,0,0)`, `getSoapIndicators()=(0,0,0,0)`,
  `getExtendedBalance()` → revert empty data (function absent in that build)
- weETH `balanceOf(AmmTreasuryWeEth)` = 486,320,372,188,819,783 wei = 0.486320372188819783 weETH

INFERRED: the weETH deployment (storage v2001 / treasury v2003) is a newer, dormant
instance that is not registered in the in-scope router's asset table. Reachable swap
surface through 0x16d1… is therefore USDC + USDT (+ ETH family) only.
HYPOTHESIS (untested): the 0.486 weETH is residual from a seed/withdraw cycle; or a
separate (out-of-scope) router manages it. UNKNOWN: whether any in-scope path reaches it.

Next check queued: enumerate router dispatch selectors for `*WeEth*` service ids to
confirm the pool is unreachable, and re-run the identity probe on the ETH pool
(AmmTreasuryEth 0x6339…eE4E) which the lens may or may not serve.

## Harness (committed)
- `findings/harness/fork-snapshot.sh` — anvil fork + full read-surface snapshot + first-pass invariant
- `findings/harness/invariant-probe.sh` — assets-vs-liabilities identity on all pools, single command
- `findings/snapshots/20261224T213128Z/` — raw probe output of the first fork run

## M-003 — CORRECTION: weETH pool IS reachable through the in-scope router (scope fact)

M-002 above is superseded. The earlier `IPOR_017` came from calling `getAmmPoolsLensConfiguration`,
which the router always sends to the **legacy** lens (`ammPoolsLens` 0x1f44…e04a); that lens does not
know BaseV1 assets. It was a wrong probe, not a scope fact.

OBSERVED (block ≈ 26,703,938, RPC ethereum-rpc.publicnode.com, read-only):
- `IporProtocolRouter(0x16d1…26fd).getConfiguration()` returns the 18-field BaseV1 struct:
  ammSwapsLens 0x476c44e6…, ammPoolsLens 0x1f44c5ad…, **ammPoolsLensBaseV1 0xce96800a16791d68ee96706915ead714d67db70d**,
  assetManagementLens 0x1d4c4c07…, ammOpenSwapService 0x4ef45ecc…, closeSwap{Usdt,Usdc,Dai},
  ammCloseSwapLens 0x066cbd24…, ammPoolsService 0x912ae5d9…, governance 0xb64f7130…,
  LM lens, pwToken lens, flow 0xd3486d81…, stake 0x3790383f…,
  **stEth 0xae7ab965…, weEth 0xcd5fe23c…, usdm 0x59d9356e…**
- `StorageLibBaseV1` slot 1,000,012 (`AssetServices`) + `cast index address <asset> 1000012`:
  - weETH → ammPoolsService **0x6966defb920d4d0aa8886feddc7f84e1b1c5a318**, openSwap **0x0**, closeSwap **0x0**
  - stETH → poolsService 0xcd96ba89…, openSwap 0x0ccccdc5…, closeSwap 0xa07f30cb…
  - USDC → all zero (legacy pools use the other storage lib; expected)
- `router.getIpTokenExchangeRate(weETH)` → **1108586957762390199** (1.108586957762390199);
  `--trace` shows router → impl → lensBaseV1 0xce96 (delegatecall) → AmmTreasuryWeEth.getLiquidityPoolBalance,
  getSoapIndicators, oracle.calculateAccruedIbtPrice(weETH)=1e18, ipweETH.totalSupply.
  (Direct calls to 0xce96 revert empty because the lens is delegatecalled and reads router storage — expected.)
- `router.provideLiquidityWeEthToAmmPoolWeEth(...)` from a random EOA → revert
  `ERC20: insufficient allowance` ⇒ the call path reaches the weETH pool service (not `ROUTER_INVALID_SIGNATURE`).
- `router.redeemFromAmmPoolWeEth(...)` → `IPOR_403` (caller holds no ipTokens).

INFERRED: in-scope surface actually reachable = USDC + USDT (swap + liquidity), **stETH and weETH
(liquidity provide/redeem + exchange rate)**. weETH has no open/close swap services ⇒ no swap surface there.
Scope is therefore *wider* than M-002 recorded: AmmStorageWeEth/AmmTreasuryWeEth/ipweETH are live,
router-reachable accounting code, not dormant.

## M-004 — weETH accounting is fully backed; storage lp bucket is not maintained (no finding)

OBSERVED:
- `AmmTreasuryWeEth.getLiquidityPoolBalance()` = 486,320,372,188,819,783 (0.486320372188819783 weETH)
  = token balance of 0xcC2f…4196 (AM vault 0x087b…a860 maxWithdraw = 0, all storage buckets = 0).
- `ipweETH(0xaC5B…6125).totalSupply()` = 438,684,912,160,995,870 (0.438684912160995870).
- exchange rate 1.108586957762390199 × supply = 0.486320372188819783 = treasury balance ⇒ **exactly backed**.
- `AmmStorageWeEth.getBalance()` = (0,0,0,0) although ipToken supply is non-zero.

INFERRED: in the BaseV1 architecture the treasury's `getLiquidityPoolBalance()` is the accounting source of
truth — it recomputes from `tokenBalance + AM.maxWithdraw − (collatPF + collatRF + pubFee + treasury +
liquidationDeposits)` and **ignores the storage `liquidityPool` bucket**. So the zero bucket is not a
stuck-funds condition: `AmmPoolsServiceBaseV1._redeem` reads only the treasury figure, burns ipTokens and
transfers from the treasury. No unbacked claim, no finding. Recorded so a later tick does not re-chase it.

## M-005 — HYPOTHESIS: signed→unsigned cast in `getLiquidityPoolBalance` is a revert (freeze) condition

`AmmTreasuryBaseV2.getLiquidityPoolBalance()` (repo HEAD) computes
`(tokenBal + AM.maxWithdraw − collatPF − collatRF − pubFee − treasury − liqDeposits).toUint256()`.
If pay-fixed collateral ever exceeds assets at that instant, `.toUint256()` reverts ⇒ provide/redeem and the
lens exchange rate revert for the whole pool. UNKNOWN whether the deployed build matches and whether
liquidations make the negative state unreachable. Not testable without a fork state where collat > assets;
queued as a fork-injection experiment, not a finding.

## M-006 — Swap fee / rounding review on USDC (static + live params): NO extract, NO asymmetry

Scope of this unit: `SwapLogicBaseV1`, `SwapCloseLogicLibBaseV1`, `AmmOpenSwapServiceBaseV1`,
`AmmCloseSwapServiceBaseV1`, legacy `AmmOpenSwapService`, `AmmPoolsService`, `IpToken`, `AmmLib.getExchangeRate`.
Raw reads: `findings/snapshots/20261224T215803Z/params.raw` (block ~26,703,054, RPC publicnode, read-only).

OBSERVED — deployed USDC parameters (decoded from the two `getPoolConfiguration`-family calls):
- openingFeeRate = 0.008e18 (0.8 %/yr), openingFeeTreasuryPortionRate = 0.5e18 (50/50 LP/treasury)
- unwindingFeeRate = 0.008e18 (identical to opening rate), unwindingFeeTreasuryPortionRate = 0.5e18
- iporPublicationFee = 10e18 (= 10 USDC per open), maxSwapCollateralAmount = 250,000e18
- liquidationDepositAmount = 25 raw units (×1e12 = 0.000025 USDC), minLeverage = 10e18 (10x)
- timeBeforeMaturityAllowedToCloseSwapByBuyer(28d) = 1 day; timeAfterOpenAllowedToCloseSwapWithUnwinding(28d) = 7 days
- minLiquidationThreshold…ByBuyer = 0.99e18, …ByCommunity = 0.995e18 (i.e. only near-total-loss is liquidatable)
- redeemFeeRate = 0.005e18 (0.5 %), redeemLpMaxCollateralRatio = 1e18
- ipUSDC exchangeRate = 1.3188268978257087 ; totalSupply = 70,196.48010391228 ; rate×supply = 92,577.006 wad
  ⇒ consistent with M-001 accrued `liquidityPool` 92,577.048 (residual = SOAP/rounding). Exchange rate is
  `division((LP − SOAP)·1e18, ipTokenSupply)` (`AmmLib.getExchangeRate`), round-half-up.

OBSERVED (source, repo HEAD 434327d) — rounding directions:
- `IporMath.division` rounds HALF-UP (x + y/2)/y; used for mint (`wad·1e18/rate`), redeem (`ip·rate/1e18`),
  and `convertWadToAssetDecimals`. Both provide and redeem therefore round in the USER's favour, but by <1
  asset unit per op; the 0.5 % redeem fee and 10 USDC publication fee dominate by 6+ orders of magnitude.
- Interest uses ABDK quad precision; `_toQuadruplePrecisionInt` adds +1 only for positive remainders
  (`number % decimals > 0` is false for negatives) → sub-wei asymmetry only.

INFERRED (numeric model from the deployed params, `python3`):
- Same-block open+close by buyer is BLOCKED: close before maturity is an unwind, and unwind is refused while
  `block.timestamp − open ≤ 7 days` (`SWAP_CANNOT_CLOSE_WITH_UNWIND_ACTION_IS_TOO_EARLY`). No same-block asymmetry.
- Round-trip fee drag for a 28d swap closed at the earliest allowed t+7d = 0.1074 % of notional
  (open 0.0614 % + unwind 0.0460 %). Break-even needs the opposite-leg offered rate to move ~1.87 % in 7 days
  — market risk, not an accounting defect. Closing in the last pre-maturity day (t+27..28d) has zero unwind fee
  by design (`timeBeforeMaturity…ByBuyer = 1 day`).
- Provide→redeem 1,000 USDC at current rate returns 995.0 USDC (−5.0 = 0.5 % fee). No dust arbitrage.
- The `COLLATERAL_IS_NOT_SUFFICIENT_TO_COVER_UNWIND_SWAP` guard (`collateral + pnl > unwindFee`) provably
  prevents the `collateral − absPnl` underflow in `_transferDerivativeAmount`; loss path is safe.

VERDICT: no payable finding on the swap fee/rounding surface. Recorded so future ticks do not re-chase it.

## BLOCKER (tool + command + exit) — fork open→close PoC cannot be built without the signer key

`openSwap*` requires `RiskIndicatorsInputs` carrying an EIP-712 signature verified against the immutable
`messageSigner` (`AmmOpenSwapService.messageSigner`). The key is off-chain/held by IPOR. On an anvil fork we
cannot mint that signature, and `vm.store`/immutable-etching the signer would make the PoC non-representative.
⇒ empirical round-trip measurement must instead be RECONSTRUCTED from historical on-chain data
(`SwapOpened`/`CloseSwap` events + `getSwap(direction,id)`), which is reproducible with `cast` alone, no signature.

## M-007 — stETH (ETH) pool accounting identity measured: BALANCED (no finding), plus a valuation trap

OBSERVED (read-only, publicnode + drpc, block 26,703,083 = latest at tick start):
- stETH pool resolved from AssetServices[stETH] at router StorageLibBaseV1 slot 1000012:
  `AmmPoolsServiceStEth` = 0xcd96ba8995e6e0146df363b80e6f1f2b93fbebbc. Its immutables give
  asset=0xae7a…D7fE84 (stETH), ipToken=0xc40431b6C510AeB45Fbb5e21E40D49F12b0c1F0c,
  **ammTreasury=0x63395EDAF74a80aa1155dB7Cd9BBA976a88DeE4E** (in-scope proxy), 
  ammStorage=0x08a8Ec037DF2e54194B397cd7c761631440197c6 (**NOT one of the 11 in-scope addresses**),
  ammAssetManagement=0xB8a451107A9f87FDe481D4D686247D6e43Ed715e.
- Treasury: getLiquidityPoolBalance()=30.341224062019841619 ; storage.getBalance() =
  (collatPF=0, collatRF=0, pubFee=0.36, treasury=0.711770259375914196, liqDeposits=0).
- ipstETH totalSupply = 26.099860015917816652.
- AM vault 0xB8a4…: asset()=stETH, totalAssets()=1973.604454823467483919, totalSupply()=178866.130025621427589414
  shares, treasury shares=2844.611436591447877984 ⇒ treasury AM value = 31.387372235841830912 stETH.
- stETH sitting directly at treasury = 0.025622013893001175.

INFERRED (exact rational arithmetic, `findings/snapshots/20261224T223000Z/steth-invariant.raw`):
- assets = 31.412994249734832128 stETH ; liabilities = 31.412994321395757056 stETH
- **delta = −71,660,922,272 wei = −7.166e-8 stETH** (−0.000000 % of liabilities) ⇒ balanced;
  the residual is AM share-price rounding, pool-neutral. No unbacked claim, no finding.

METHOD TRAP (recorded so no later tick reports a false positive):
Naively valuing the AM leg as `stETH.balanceOf(ammAssetManagement)` gives 2.2498 stETH and produces a
−28.65 stETH delta (≈−91 % shortfall) — a phantom insolvency. The vault holds *shares*, not tokens
(direct holdings: 2.2498 stETH + 1.56e13 wstETH). Correct leg = shares × totalAssets / totalSupply.
The `IAssetManagementLens.balanceOfAmmTreasuryInAssetManagement` helper that made the USDC/USDT probe easy
reverts for stETH (IPOR_017) and for weETH; `IAmmPoolsLensBaseV1.getIpTokenExchangeRate` also reverts (0x)
for both at this block, so exchange rate must be computed as (lp − SOAP)/supply from storage reads.

Coverage status: USDC +5.015 surplus, USDT +3.025 surplus, weETH (rate×supply == treasury balance, M-004),
stETH −7.2e-8 ⇒ all four in-scope asset pools now measured; none shows unbacked liabilities.

## M-008 — HYPOTHESIS (blocked, not a finding): archive log range required for event reconstruction

The s2d plan (rebuild historical swaps from `OpenSwap`/`CloseSwap` logs) is blocked on free public RPCs:
publicnode rejects historical ranges (`Archive requests require a personal token`, HTTP 403) and drpc caps
getLogs at 100 blocks on the free plan (error code 35). A recent 5,000-block window (26,698,084-26,703,083)
on the in-scope USDC storage 0xB3d1…4ba5 returned **zero logs** with no RPC error (OBSERVED), i.e. no cheap
recent sample; the 100,000-block window was *rejected* by the RPC (403 archive), so older history is
UNMEASURED, not empty. Reproduction needs an archive-capable endpoint or ~5k chunked 100-block requests.
