# S4 — LP deposit reachability across pools (fork, local anvil, read+local tx only)

Fork block 26,703,12x. Actors impersonated locally (anvil_impersonateAccount), no mainnet tx.

## Fact: amounts are 18-decimal normalised, not asset decimals
`provideLiquidityUsdt(0x28C6..., 1000e6)` -> `SafeERC20: low-level call failed`
`provideLiquidityUsdt(0x28C6..., 1000e18)` -> `IPOR_304` (LIQUIDITY_POOL_BALANCE_IS_TOO_HIGH)
INFERRED: the argument is a wad (1e18 scale) that the service converts with `IporMath.convertToAssetDecimals`.
Passing token decimals silently under-deposits or reverts.

## USDT pool is at its liquidity cap
| amount (wad) | result |
|---|---|
| 1000e18 | IPOR_304 |
| 1e18 | IPOR_304 |
| 0.1e18 | IPOR_304 |
| 0.01e18 | IPOR_304 |

OBSERVED pool state: liquidityPool 17,052.853054 (lens) / vault 17,200.215995; lastSwapId 463.
INFERRED: `_provideLiquidity` checks `liquidityPool + amount <= maxLiquidityPoolBalance` and the
USDT pool sits at that ceiling, so deposits are refused by design. Verification of the ceiling
itself is pending (needs `getAmmPoolsParams`/config read). NOT a finding: no fund at risk; users
can still redeem.

## weETH deposit path works and is fee-correct (see S3)
1.0 weETH in -> 902049219502306049 ipweETH -> 0.995 weETH out (-0.5% exit fee).
