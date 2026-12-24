# S5 — `getLiquidityPoolBalance()` freeze condition: mechanism confirmed in source, reachability NOT established

## OBSERVED (source, repo HEAD `contracts/base/amm/AmmTreasuryBaseV2.sol:85-97`)
```solidity
function getLiquidityPoolBalance() external view override returns (uint256) {
    AmmTypesBaseV1.Balance memory balance = IAmmStorageBaseV1(ammStorage).getBalance();
    return (IporMath.convertToWad(IERC20Upgradeable(asset).balanceOf(address(this)), assetDecimals).toInt256()
        + (IporMath.convertToWad(IERC4626(ammAssetManagement).maxWithdraw(address(this)), assetDecimals)).toInt256()
        - balance.totalCollateralPayFixed.toInt256()
        - balance.totalCollateralReceiveFixed.toInt256()
        - balance.iporPublicationFee.toInt256()
        - balance.treasury.toInt256()
        - balance.totalLiquidationDepositBalance.toInt256()).toUint256();   // <-- reverts if negative
}
```
`SafeCast.toUint256()` reverts on a negative value. The function is `view` and is read by
`_provideLiquidity`, `_redeem`, `_getExchangeRate` and the swap services, so a negative
result blocks deposits, redemptions, exchange-rate reads and swap open/close for that pool
in the same transaction.

## What must be true to trigger it
`tokenBalance(treasury) + AM.maxWithdraw(treasury)  <  collatPF + collatRF + publicationFee + treasuryBucket + liquidationDeposits`

## INFERRED reachability analysis
- Opening a swap *adds* collateral to the treasury as it is opened, so collat grows together with assets.
- LP-side losses only become real when a swap closes with the LP paying out; the close path
  guards this with `IPOR_305 CANNOT_CLOSE_SWAP_LP_IS_TOO_LOW`, i.e. the protocol refuses closes
  that would push the LP balance too low.
- A drop in `AM.maxWithdraw` (vault pause, vault loss, AM strategy failure) reduces the left-hand
  side without touching any liability bucket: it is the one input an outside party cannot set but
  a vault incident can. weETH treasury currently has `maxWithdraw = 0` and 100% of the asset in
  the treasury contract itself, so the AM term is zero today.
- No state observed on the fork (USDC, USDT, stETH, weETH) comes close to this inequality:
  measured deltas were +5.015 USDC, +3.025 USDT, and exactly-backed weETH.

## Verdict
HYPOTHESIS (still): a DoS/freeze class exists structurally, but no attacker-controlled path to
insolvency was found, and the protocol's own close guard is designed to prevent it.
NOT a finding. Next test that could falsify it: inject `totalCollateralPayFixed` above assets
with `anvil_setStorageAt` on a fork and confirm every entry point reverts (proves mechanism,
not exploitability).
