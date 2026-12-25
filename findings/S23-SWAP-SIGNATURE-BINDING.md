# S23 — SWAP SIGNATURE BINDING (static + live census) — 2026-12-25

Scope: the last reachable surface not yet reviewed — the operator-issued signature that gates
`openSwap` / `closeSwap` on the stETH, USDC and USDT pools. Read-only throughout: Sourcify v2
source fetch, `eth_call`, `eth_getStorageAt`, `eth_getCode`. No transaction, no fork
(foundry absent again this tick).

Raw output (block head 26,704,975, `eth.drpc.org`):

| file | what |
|---|---|
| `findings/snapshots/20261225T0422Z/swap-signature-probe.raw` | signer/version/asset/immutable census, 5 services |
| `findings/snapshots/20261225T0422Z/swap-pause-census.raw` | `RouterFunctionPaused` map, 10 swap selectors |
| `findings/snapshots/20261225T0422Z/swap-pause-exec-control.raw` | execution controls (router vs direct service) |
| `findings/snapshots/20261225T0422Z/swap-pause-getter-control.raw` | same map via the contract's own `paused(bytes4)` getter |
| `findings/snapshots/20261225T0422Z/swap-signature-negative-control.raw` | garbage/zero-signature rejection |
| `findings/snapshots/20261225T0422Z/legacy-swap-balances.raw` | open-swap book on all three pools |
| `findings/snapshots/20261225T0422Z/src/<service>/…` | verified sources, 5 services (Sourcify v2) |

Harness (re-runnable): `findings/harness/swap-signature-probe.py`,
`findings/harness/swap-pause-census.py`.

Services reviewed (delegatecall targets reached through the in-scope router `0x16d10400…26fd`):

| role | address | Sourcify | solc |
|---|---|---|---|
| stETH openSwap | `0x0ccccdc5b809c71ce5cd298907aad117513ab361` | match | 0.8.26 |
| stETH closeSwap | `0xa07f30cb9797b537f7bc4739477ab3a650292734` | match | 0.8.26 |
| legacy openSwap (USDC+USDT) | `0x4EF45ECcc64E4Bb36b9C46B9AD353855A48016d1` | match | 0.8.20 |
| legacy closeSwapUsdc | `0x9A9f60349E2dA59250433276B3eF474F1f69f8E8` | exact_match | 0.8.26 |
| legacy closeSwapUsdt | `0x11a02a63E9142ED929B9Fd95357762Fc7bab56F9` | exact_match | 0.8.26 |

Falsifiable claims under test
- **H1** the digest covers every field that determines economic value.
- **H2** there is no freshness control, so a captured signature is replayable.
- **H3** a third party can reuse a captured signature for profit.
- **H4** the swap surface is reachable at head.

## M-066 — H1: the digest is 10 fixed-width fields, identical in every service (OBSERVED source)

`RiskIndicatorsValidatorLib.hashRiskIndicatorsInputs` (stETH open/close, legacy close) and the
inlined copy in the legacy openSwap bundle compute, byte for byte:

```solidity
keccak256(abi.encodePacked(
    inputs.maxCollateralRatio, inputs.maxCollateralRatioPerLeg, inputs.maxLeveragePerLeg,
    inputs.baseSpreadPerLeg,   // int256
    inputs.fixedRateCapPerLeg, inputs.demandSpreadFactor, inputs.expiration,
    asset, tenor, direction))
```

Mechanical check (all four extracted copies hash to the same field string, sha256 prefix
`7fa76e34c6be`): `python3` over `snapshots/…/src/*/**/RiskIndicatorsValidatorLib.sol`. The legacy
0.8.20 bundle's inlined library carries the identical body (read at bundle lines 5701-5750).

Then `hash.recover(signature)` — OpenZeppelin `ECDSA.recover(bytes32,bytes)`, i.e. the digest is
wrapped as an **EIP-191 `eth_sign` personal message** (`"\x19Ethereum Signed Message:\n32"`,
`ECDSA.sol` line 165). Consequences:

- **there is no EIP-712 domain separator at all** — no `chainId`, no `verifyingContract`, no
  `name`/`version`. The brief's assumption "(a) exact struct + DOMAIN_SEPARATOR" is refuted: there
  is nothing to read, `domainSeparator()` does not exist in this code.
- `abi.encodePacked` over 10 fixed-width words (uint256 ×9 + address) is unambiguous: no
  packed-encoding collision is constructible.
- low-s is enforced (`s > 0x7FFF…B20A0` rejected) and `v ∉ {27,28}` rejected → no signature
  malleability; there is no EIP-1271 contract-signature fallback, so only an EOA can be the signer.

**Fields inside the digest:** the six risk limits, `expiration`, `asset`, `tenor`, `direction`.
**Fields outside the digest:** caller (`msg.sender`), `beneficiary`, `inputAsset`, collateral
amount, leverage, `acceptableFixedInterestRate`, swap id. Each of those is bounded elsewhere
instead (M-067), so "outside the digest" is not by itself a defect.

## M-067 — H1: every unbound field is bounded by a signed limit or an immutable (OBSERVED)

The signature authorises a *risk envelope* for `(asset, tenor, direction)`, not one trade. The
caller supplies the trade. What the caller can do with a captured envelope:

| unbound field | what bounds it | measured value (stETH pool, head 26,704,975) |
|---|---|---|
| collateral | `maxSwapCollateralAmount` immutable | **50.000000 stETH** (`0x1dbd0920` = 50e18) |
| leverage | `minLeverage` immutable + signed `maxLeveragePerLeg` | min **10.0x** (`0x20f6f76f` = 10e18) |
| notional | derived: `SwapLogicBaseV1.calculateSwapAmount(tenor, amount, leverage, …)` | — |
| pool exposure | signed `maxCollateralRatio` / `maxCollateralRatioPerLeg` (`LP_COLLATERAL_RATIO_EXCEEDED`, `AmmOpenSwapServiceBaseV1._validateLiquidityPoolCollateralRatioAndSwapLeverage`) | — |
| price | not caller-chosen: the AMM returns `offeredRateValue`; the caller may only accept (`acceptableFixedInterestRate >= offered` for pay-fixed, `<= offered` for receive-fixed) | openingFeeRate **0.05%** (`0xf9067e0f` = 5e14) |
| input asset | `onlySupportedInputAsset` (stETH: asset / WETH / ETH sentinel / wstETH, all 1:1) | — |
| beneficiary | must be non-zero (`IporErrors.WRONG_ADDRESS`); pay-out accounting always credits `swap.buyer` | — |

So a captured signature lets an attacker trade **only inside the limits the signer itself chose**,
at **prices the AMM computes**. There is no field whose omission moves value from the pool to the
caller. H1 CONFIRMED (nothing economically relevant is missing), **no finding**.

## M-068 — H2: no nonce, expiration-only freshness; replay is real but worthless (OBSERVED)

`verify()` requires `inputs.expiration > block.timestamp` (`RiskIndicatorsValidatorLib` line 16-17)
and nothing else. No nonce, no per-caller binding, no single-use marker. A signature captured from
the mempool is therefore replayable by anyone, unlimited times, until `expiration`.

Impact: a replayer can (a) open a swap inside the same envelope, paying the same 0.05% opening fee
the legitimate user would pay, and (b) front-run the legitimate tx so its
`acceptableFixedInterestRate` check fails (order-dependent rate via demand spread). Both cost the
attacker a real position at AMM price. **H2 CONFIRMED (replay exists), H3 REFUTED (no profit):**
replay buys access to a facility the signer already authorised, at fair price. Not payable,
informational at most. `expiration` is operator-chosen and UNKNOWN per request; a captured payload
was not observed this tick (all pools have zero swaps, M-071), so the live window length is
UNKNOWN.

## M-069 — live signer census: one key, router-storage for v2, immutable for legacy (OBSERVED)

| read | value |
|---|---|
| router storage slot **1000009** (`StorageId.MessageSigner`) | `0xe10ceaaf30885fbce8e58d044355990931ea71fd` |
| `messageSigner()` on legacy openSwap `0x4EF45ECc…16d1` | `0xe10ceaaf…71fd` (identical) |
| `messageSigner()` on closeSwapUsdc `0x9A9f6034…f8E8` | `0xe10ceaaf…71fd` |
| `messageSigner()` on closeSwapUsdt `0x11a02a63…56F9` | `0xe10ceaaf…71fd` |
| stETH open/close services | no getter; own-context slot 1000009 = **0** → they read the router's storage through delegatecall (`StorageLibBaseV1.getMessageSignerStorage().value`) |

One signer key serves all five services. Cross-**asset** reuse is blocked by `asset` being in the
digest (USDC `0xA0b8…eB48` ≠ USDT `0xdAC1…1ec7` ≠ stETH `0xae7ab9…fE84`). Cross-**deployment**
reuse (another chain, same signer, same asset address) is possible in principle because no chainId
or verifyingContract is bound (M-066) — impact is nil for the same reason as M-068: only the risk
envelope travels, never a value claim. UNKNOWN whether the same key is the signer on any other
deployment.

## M-070 — NEW STATE FACT: every openSwap entry point is PAUSED, every closeSwap is not (OBSERVED)

`RouterFunctionPaused` = `mapping(bytes4 => uint256)` at router slot **1000005**
(`StorageId.RouterFunctionPaused` = 5 + 1000000); value = `keccak256(bytes32(bytes4) ++ slot)`.
Read at head 26,704,975 (`swap-pause-census.raw`):

| selector | entry point | paused |
|---|---|---|
| `0xa9c659c3` | `openSwapPayFixed28daysStEth` | **1** |
| `0xa8e36d85` | `openSwapReceiveFixed28daysStEth` | **1** |
| `0x57a4aa30` | `openSwapPayFixed28daysUsdc` | **1** |
| `0xe48acfc2` | `openSwapPayFixed28daysUsdt` | **1** |
| `0x9606f781` | `closeSwapsStEth` | 0 |
| `0x260c0142` | `emergencyCloseSwapsStEth` | 0 |
| `0xa5450264` | `closeSwapsUsdc` | 0 |
| `0xef04a40e` | `closeSwapsUsdt` | 0 |
| `0x8d723b03` | `emergencyCloseSwapsUsdc` | 0 |
| `0xc7f6ab8a` | `emergencyCloseSwapsUsdt` | 0 |

Independently confirmed by execution: `eth_call` through the router with a garbage signature
returns `IPOR_015` (= `IporErrors.METHOD_PAUSED`, `AccessControl.sol:124`) for
`openSwapPayFixed28daysStEth`, `…Usdc` and `…Usdt` (`swap-pause-exec-control.raw`), while
`closeSwapsUsdc` does **not** return `IPOR_015` (it reaches the delegatecall and fails inside my
nested-tuple encoding — an ABI error, not a pause).

Third, independent confirmation through the contract's own getter `paused(bytes4)` (`0x59237eba`) at head
26,704,993 (`swap-pause-getter-control.raw`): `paused(a9c659c3)=1`, `paused(57a4aa30)=1`,
`paused(e48acfc2)=1`, `paused(a5450264)=0`, `paused(9606f781)=0`. This also validates the slot-1000005
mapping math against the deployed getter, and it reproduces the same value the earlier
`RENEWAL-REQUEST.md` drill recorded for `0x57a4aa30` at block 26,703,435 => the pause has been in
place across ~1,558 blocks, not a transient.

This corrects the standing framing in S13/the brief ("`paused()=0` on all key selectors"): the
**global** pause is 0 but the **per-function** pause map halts all swap opening. Only exits are
live. Corroborated by the books being empty (M-071): openings stopped long enough ago that no swap
is open anywhere.

## M-071 — the swap surface is economically inert at head (OBSERVED)

`getBalancesForOpenSwap()` (`0x6c2c986e`), head 26,704,975:

| pool | collateral payFixed | notional payFixed | collateral receiveFixed | notional receiveFixed |
|---|---|---|---|---|
| stETH (storage `0x08a8Ec03…97c6`) | 0 | 0 | 0 | 0 |
| USDC (storage `0xB3d1c1aB…4ba5`) | 0 | 0 | 0 | 0 |
| USDT (storage `0x364f1163…B1CE`) | 0 | 0 | 0 | 0 |

Plus stETH treasury LP balance 30.334765 stETH. So: no open swap exists to close, and no new swap
can be opened (M-070). Whatever the signature-binding design might leak, **there is currently no
value flow through it**. Any future payable claim in this class requires a measured change in the
pause map or in the open-swap books, re-read at that pin.

## M-072 — the router pause is NOT enforced by the services; the bypass is inert (OBSERVED + INFERRED)

A/B with the *same* selector and calldata (`swap-pause-exec-control.raw`):

| path | result |
|---|---|
| router `0x16d10400…` + `0x57a4aa30` (openSwapPayFixed28daysUsdc), garbage sig | `IPOR_015` METHOD_PAUSED |
| **direct** service `0x4EF45ECc…` + `0x57a4aa30`, same calldata | `ECDSA: invalid signature` |

OBSERVED: the pause lives only in the router's `AccessControl` modifier; the service body is
reachable directly and the signature check is the first thing that runs there. The stETH services
cannot be driven this way at all — their `messageSigner` is read from the *router's* storage slot
1000009, which is 0 in the service's own context, so `recover(...) == 0` can never hold (M-069).

INFERRED (static, ordering read in the deployed sources): even for the legacy service, a direct
call cannot complete. The first state write,
`AmmStorage.updateStorageWhenOpenSwapPayFixedInternal` (`AmmStorage.sol:259-262`), is
`onlyRouter` (`require(msg.sender == _iporProtocolRouter, IporErrors.CALLER_NOT_IPOR_PROTOCOL_ROUTER)`),
and it precedes `_transferTotalAmountToAmmTreasury` in `AmmOpenSwapServiceBaseV1._openSwapPayFixedInternal`.
`AmmStorageBaseV1` carries the same `onlyRouter` (bundle line 5176). So a pause bypass reverts
atomically before any token moves. **No impact; the router pause is not a bypassable control in
effect.** Not tested with a valid signature (impossible without the signer key) — HYPOTHESIS
refuted by code path, would be settled by a fork test with a local signer.

## M-073 — METHOD (binding for later ticks)

- Sourcify v2 `match` is **not** proof of bytecode identity: the legacy openSwap `0x4EF45ECc…16d1`
  is reported `match`/`match`, yet the deployed runtime does **not** contain selector `0x6f44bb69`
  (`getPoolConfiguration(address)`) which the published flattened source defines
  (`substr=n`, `PUSH4` absent; `messageSigner()` `0x080387b4`, `openSwap…Usdc` `0x57a4aa30`,
  `openSwap…Usdt` `0xe48acfc2` are present). Diff the selector sets before treating a source as the
  deployed build. Consequence here: the legacy-openSwap digest is INFERRED from a near-miss source;
  the two legacy closeSwap services and both stETH services are selector-consistent and were
  confirmed by execution (`ECDSA: invalid signature` reached on `0x57a4aa30`).
- `hash.recover(sig)` in OZ 4.x is the **eth_sign** digest; a zero/garbage signature reverts with
  `ECDSA: invalid signature` *before* any state read, which is a cheap, always-available proof that
  a signature gate is in the path (no key needed).
- Selectors used: `messageSigner()` `0x080387b4`, `iporPublicationFee()` `0x1650fee0`,
  `getBalancesForOpenSwap()` `0x6c2c986e`, `getLiquidityPoolBalance()` `0x4fcf9f71`. `paused()`
  is not `RouterFunctionPaused` — read slot 1000005, not slot 1000002.
- A nested `((struct),(struct))` calldata with a `bytes` member must pad the bytes to whole words
  *and* set the inner offsets from the true struct size (12 words when the signature is 65 bytes);
  a mis-sized offset produces `Address: low-level delegate call failed`, indistinguishable from a
  protocol revert. Do not read a pause state off that error — read the storage map.

## Verdict

- H1 CONFIRMED: the digest covers all six risk limits plus `asset`/`tenor`/`direction`; every
  unbound trade parameter is capped by a signed limit or an immutable. **No field-outside-digest
  finding.**
- H2 CONFIRMED / H3 REFUTED: replay is possible by design (expiration only, no nonce) but buys
  nothing beyond the signer's own envelope at AMM price. Not payable.
- H4 REFUTED at head: all swap openings are paused and all three pools hold zero open swaps.
- New state facts recorded: one message signer for all five services (`0xe10ceaaf…71fd`), the
  per-function pause map (open = paused, close = live), and that the router pause is a router-only
  control whose bypass is atomically inert.

**Class CLOSED. No payable finding.**
