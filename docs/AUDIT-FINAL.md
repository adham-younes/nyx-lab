# IPOR engagement — final surface verdict (2026-12-25)

## Reachable surface, measured end to end
| entry point | state | evidence |
|---|---|---|
| `provideLiquidityUsdc/Usdt` | capped | `IPOR_304` at 1000e6 and at wad scale (S4) |
| `provideLiquidityStEth` / `provideLiquidityWEth` / `provideLiquidityEth` | open, fee-correct | round-trip −0.500004 % (S9) |
| `provideLiquidityWeEthToAmmPoolWeEth` | open, fee-correct | round-trip −0.5 % (S3) |
| `redeemFromAmmPool*` | open, fee-correct | same measurements |
| `openSwapPayFixed28daysUsdc` (and peers) | paused + signer-gated | `IPOR_015`; after a fork-only unpause `IPOR_012`; then `ECDSA: invalid signature length`; source requires `recover == signer` **and** `expiration > now` (S7, S8) |
| `provideLiquidity(address,address,uint256,address)` | not registered | `IPOR_012` |
| oracle update | not permissionless | `IPOR_202` |
| governance (`addAppointed*`, pause) | admin-gated | `IPOR_014` |
| `IpToken.mint/burn` | `onlyTokenManager` | source review |
| `AmmStorage` mutators | `onlyRouter` on `msg.sender` → unreachable via delegatecall | source review |
| absolute-balance patterns | 4 sites, 1 reachable | class audit in S10 |

## Findings produced
- **S10 — stETH deposit sweeps the router's whole stETH balance to the caller.** PoC on fork:
  0.001 stETH donated to the router captured by a 1-wei ETH deposit. Severity **Low/Informational**
  (live exposure 1 wei; no treasury/user funds reachable).
- Companion: the same pattern in the swap path credits the treasury (unreachable), in the weETH path is
  unregistered (`IPOR_012`), and the router refunds stray ETH to any caller (balance 0).
- M-014/M-015: oracle update permission and rate donation sensitivity — closed, not payable.

## Verdict
No payable vulnerability exists on the reachable IPOR surface. A payable finding needs either an
operator renewal with a wider scope (signer/off-chain surface) or a pivot to a program with an open
surface. Both are one-line decisions for the operator; the mechanism to execute either is tested and in
the repo (`nyx/renew-mission.sh`, `docs/PIVOT-ZEST-V2.md`).
