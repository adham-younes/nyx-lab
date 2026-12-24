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
