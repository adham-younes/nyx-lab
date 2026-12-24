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
