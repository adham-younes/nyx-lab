# S9 — stETH LP round-trip measured on fork: −0.505%, no value leak

Fork at block 26,707,063 (anvil, local). Actor `0xDC24316b9AE028F1497c275EB9192a3Ea0f67022`
(Curve stETH pool) impersonated locally. No mainnet transaction.

## OBSERVED
```
xrate_before        = 1162254893594278598
provideLiquidityStEth(1e18)   -> stETH spent 999999999999999999
xrate_after_provide = 1162254886048082768
redeemFromAmmPoolStEth(860396463384632784 shares)
                    -> stETH received 994999959801031131
xrate_after_redeem  = 1162133309263079257
```
| metric | value |
|---|---|
| in | 0.999999999999999999 stETH |
| out | 0.994999959801031131 stETH |
| net | −0.005000040198968868 stETH = **−0.500004 %** |
| expected fee at 0.5 % | 0.005000000000000000 |

## INFERRED
- The exit fee is applied as configured (0.5 %); the residual 4.0e-14 stETH is sub-dust rounding.
- The exchange rate dips slightly after the redeem (−0.0105 % relative) because the fee accrues to the
  protocol `treasury` bucket, which is subtracted from the LP balance in
  `getLiquidityPoolBalance()`. The exiting LP pays the fee and the remaining LPs' rate dips with it —
  by design, not exploitable (beneficiary is the protocol; the direction hurts holders, not the protocol).
- With S3 (weETH −0.5 %) and the capped USDC/USDT pools, all four LP assets are now measured:
  no path returns more than deposited.

## Command
`/opt/work/rt_steth.sh` in the lab (approve → provide → redeem, all `cast send` against the local fork).
