# S7 — Deployed router ABI resolved + pause map (block 26,703,1xx, fork, read-only)

## Why earlier ABI guesses failed
The deployed `openSwap*`/`closeSwap*` functions take a `RiskIndicatorsInputs` struct with **8 fields**,
the last being `bytes signature`:
`(uint256 maxCollateralRatio, uint256 maxCollateralRatioPerLeg, uint256 maxLeveragePerLeg,
  int256 baseSpreadPerLeg, uint256 fixedRateCapPerLeg, uint256 demandSpreadFactor, uint256 expiration,
  bytes signature)`
Every 6- and 7-field variant I tried earlier is unregistered (`IPOR_012`). The registered one is:

```
openSwapPayFixed28daysUsdc(address,uint256,uint256,uint256,(uint256,uint256,uint256,int256,uint256,uint256,uint256,bytes))
selector = 0x57a4aa30   -> reverts IPOR_015 (METHOD_PAUSED), not IPOR_012
```

Method used: registration oracle on the fork — `cast call <router> 0x<selector>`; `IPOR_012`
(ROUTER_INVALID_SIGNATURE) = unregistered, anything else = registered. 233 candidate signatures
(from the 2024-era interfaces, struct-expanded) were probed; the full result file is
`/opt/work/sel_probe.txt` in the lab.

## Pause map — `router.paused(bytes4)` (OBSERVED)
| business function | paused |
|---|---|
| `openSwapPayFixed28daysUsdc` | **true** |
| `openSwapPayFixed28daysUsdt` | **true** |
| `openSwapPayFixed28daysStEth` | false |
| `closeSwapsUsdc` | false |
| `closeSwapsUsdt` | false |
| `provideLiquidityUsdc` | false |
| `redeemFromAmmPoolUsdc` | false |
| `provideLiquidityWeEthToAmmPoolWeEth` | false |
| `redeemFromAmmPoolWeEth` | false |
| `provideLiquidityStEth` | false |

## Consequences (INFERRED)
1. USDC and USDT pools cannot open new swaps at all: the entry point reverts `IPOR_015` for every
   caller, so the signer question (EIP-712 risk indicators) never even becomes the binding blocker there.
2. Both legacy pools are also at their deposit ceiling (`IPOR_304`), so USDC/USDT are closed for new
   business in both directions; only redemptions and closes are live, and both pools have zero
   open collateral (`collatPF = collatRF = 0`, lastSwapId 1,378 / 463).
3. The only asset whose swap opening is not paused is **stETH** (LP 30.341220849221826415 stETH);
   opening still requires a valid off-chain signature over the risk indicators, which the emulator
   cannot mint, but a *historical* signed payload could be replayed from chain data.
4. Therefore the reachable in-scope surface today is: LP provide/redeem (USDC/USDT capped, weETH
   fee-correct, stETH untested), lens reads, governance (admin-gated). No payable bug was found in
   any of it, and no swap-based bug is reachable on USDC/USDT by anyone.

## Status
Scope fact, not a vulnerability. It decides the strategy: either replay a historical stETH/legacy
signed-risk payload to exercise the live swap path, or move to a program whose surface is live.
