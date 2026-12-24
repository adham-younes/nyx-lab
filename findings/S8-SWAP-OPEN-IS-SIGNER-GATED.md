# S8 — Swap opening is closed to every third party (pause + off-chain signer). End of the swap surface.

Fork, block 26,703,1xx. Only local anvil transactions; nothing sent to mainnet.

## OBSERVED — the three walls, in the order the router checks them
1. **Pause.** `router.paused(0x57a4aa30) = true`. Every call reverts `IPOR_015` (METHOD_PAUSED)
   before reaching the service.
2. **Fork-only bypass.** Impersonating the router owner `0xD92E9F039E4189c342b4067CC61f5d063960D248`:
   ```bash
   cast send $RT "unpause(bytes4[])" "[0x57a4aa30]" --from $OWNER --unlocked
   # note: unpause takes bytes4[]; "unpause(bytes4)" is unregistered -> IPOR_012
   # paused_after = false
   ```
3. **Signature.** With the pause lifted, `openSwapPayFixed28daysUsdc(…, (…,bytes signature))` with an
   empty signature reverts `ECDSA: invalid signature length`.

## OBSERVED — the verifier (source `contracts/libraries/RiskIndicatorsValidatorLib.sol:10-19`)
```solidity
bytes32 hash = hashRiskIndicatorsInputs(inputs, asset, tenor, direction);
require(hash.recover(inputs.signature) == signerAddress, IporErrors.RISK_INDICATORS_SIGNATURE_INVALID);
require(inputs.expiration > block.timestamp, IporErrors.RISK_INDICATORS_EXPIRED);
```
- The digest binds the risk inputs to the **asset, tenor and direction**, and the recovered address must
  equal IPOR's signer.
- `expiration` is enforced against `block.timestamp`, so a historical payload cannot be replayed.

## INFERRED — consequence for this engagement
- No third party (attacker included) can open a swap on any IPOR pool: the payload must be signed by
  IPOR's off-chain key and must not be expired. Replay of on-chain history is blocked by the
  expiration check, and forgery is blocked by ECDSA.
- USDC/USDT cannot open swaps even with an operator pause lift, and both pools are at their deposit
  ceiling with zero open collateral. stETH is unpaused but equally signer-gated.
- Therefore the swap/PnL/liquidation surface of this deployment is **not reachable** by an external
  actor; an auditor cannot exercise it without IPOR's signer, and neither can an attacker.

## What remains reachable in scope (all measured, none payable)
| surface | state |
|---|---|
| LP provide/redeem USDC/USDT | deposits refused by pool ceiling (`IPOR_304`), redemptions live |
| LP provide/redeem weETH | live, exit fee 0.5%, no value leak |
| LP provide/redeem stETH | live, untested round-trip (next candidate) |
| lens reads | read-only |
| governance | owner/guardian gated (`IPOR_014`, `IPOR_202`) |
| ipToken ERC20 | standard, mint/burn restricted to the pools service |
