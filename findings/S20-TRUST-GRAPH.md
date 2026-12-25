# S20 — TRUST GRAPH (static + live wiring census) — 2026-12-25

Scope: the *dependencies* the 11 in-scope contracts trust, and whether any of those
pointers can be moved by a non-owner. Read-only: `eth_call`, `eth_getCode`,
`eth_getStorageAt` only. No transaction, no fork needed.

Raw output: `findings/snapshots/20261225T0323Z/trust-graph.raw` (block 26,704,677)
Harness: `findings/harness/trust-graph-probe.sh` (re-runnable, `bash trust-graph-probe.sh [block]`)
Sources: router impl `0xcc735caf…` from Sourcify v2 (`…/router-impl-sourcify.json`),
legacy pools service `0x912AE5d9…`, legacy storage `0x622827f7…` (stored 2026-12-25T0021Z).

Falsifiable claims under test
- H1 every dependency an in-scope contract points at has code and is the contract S1/S12 recorded.
- H2 the router's mutable per-asset service mapping resolves to the expected services.
- H3 no non-owner can re-point any of that wiring, and no non-owner can upgrade an in-scope proxy.

## M-051 — H1 CONFIRMED: treasury wiring is immutable and correct (OBSERVED)

`AmmTreasuryBaseV2` (impl `0x30ae182c…` stETH, `0xb1c0ccb1…` weETH) keeps its wiring in
**immutables**, not storage (source: constructor, `asset_/router_/ammStorage_/ammAssetManagement_`).
Live reads at 26,704,677:

| treasury | asset | dec | router | ammStorage | ammAssetManagement |
|---|---|---|---|---|---|
| T_STETH `0x63395EDA…eE4E` | `0xae7ab965…fE84` | 18 | `0x16d10400…26fd` | `0x08a8Ec03…97c6` | `0xB8a45110…715e` |
| T_WEETH `0xcC2fF2D3…4196` | `0xCd5fE23C…b7ee` | 18 | `0x16d10400…26fd` | `0x77Fe3a8E…e3b5` | `0x087b4042…a860` |

Legacy `AmmTreasury` (`0x866d6c95…` USDC, `0xabcb3ad4…` USDT) also returns immutables via
`getConfiguration()`: `(asset, 6, ammStorage, assetManagement, router)` =
`(0xA0b8…eB48, 6, 0xB3d1…4ba5, 0x43Ee…7cA2, 0x16d1…26fd)` and
`(0xdAC1…1ec7, 6, 0x364f…B1CE, 0xAbAb…8E3e, 0x16d1…26fd)`.
Both `paused()=false`, `owner()=0xD92E9F03…`. Every value equals the S1/S12 record: no drift,
no missing code (all dependencies 12,655–24,525 bytes of runtime code).

OBSERVED: `getConfiguration()` on the two BaseV1 storages (`S_STETH 0x08a8Ec03…`,
`S_WEETH 0x77Fe3a8E…`) reverts with empty data — that selector does not exist in
`AmmStorageBaseV1` (the legacy `AmmStorage` has it, the BaseV1 build does not). Not a defect,
just an interface difference; the storages are still bound to their treasuries through
`getBalance()`/`onlyRouter` (S11/S12).

## M-052 — H2 CONFIRMED: per-asset services (OBSERVED)

Router `getAmmGovernancePoolConfiguration(asset)` (9 fields, `IAmmGovernanceLens`) and the
`StorageLibBaseV1.AssetServices` mapping (`mapping(address => (address,address,address))` at
slot 1000012, base = `keccak256(abi.encode(asset, 1000012))`):

| asset | ammPoolsService | ammOpenSwapService | ammCloseSwapService |
|---|---|---|---|
| stETH | `0xcd96BA89…EbBc` | `0x0ccccdc5…b361` | `0xa07f30cb…2734` |
| weETH | `0x6966DEfb…a318` | 0 | 0 |
| USDC | 0 (routes to immutable) | 0 | 0 |
| USDT | 0 (routes to immutable) | 0 | 0 |

The zero rows are **by design**, not a gap: `IporProtocolRouterEthereum._getRouterImplementation`
returns the *immutable* `ammPoolsService` / `ammOpenSwapService` / `ammCloseSwapServiceUsdc/Usdt`
for the legacy selectors and only consults the mapping for stETH/weETH (source lines 149–316).
Immutable service addresses read live: `ammPoolsService 0x912AE5D9…f337` (21,056 B),
`ammOpenSwapService 0x4EF45ECc…16d1` (12,655 B), `ammCloseSwapServiceUsdc 0x9A9f6034…f8E8`,
`…Usdt 0x11a02a63…56F9` (24,525 B each), `ammGovernanceService 0xB64F7130…0470` (12,531 B).

Consequence for the open swap lead: weETH has **no** swap surface wired (openSwap/closeSwap = 0),
so swap-driven rate depression is unreachable on the weETH pool; stETH and USDC/USDT do have
swap services wired. Governance config per pool (asset, decimals, storage, treasury, vault,
poolsTreasury, poolsTreasuryManager, charlieTreasury, charlieTreasuryManager) matches S1/S12 for
all four assets; the two protocol treasuries `0x558c8eb9…b7e0` / `0x75DC1059…299f` both have code
(171 B) and the same manager `0xB7bE8279…3459` as the pools treasury manager.

## M-053 — H3 CONFIRMED: every wiring setter is owner-gated (OBSERVED)

`eth_call --from 0x…dEaD` on the router (no tx, exact revert data captured in the raw file):

| selector | call | result |
|---|---|---|
| `0x5f7946a8` | `setAssetServices` | `IPOR_014` CALLER_NOT_OWNER |
| `0xf9a1f134` | `setAmmGovernancePoolConfiguration` | `IPOR_014` |
| `0x0f976858` | `setAssetLensData` | `IPOR_014` |
| `0x4b36df53` | `setMessageSigner` | `IPOR_014` |
| `0xe09da465` | `addAppointedToRebalanceInAmm` | `IPOR_014` |
| `0x16184ba3` | `setAmmPoolsParams` | `IPOR_014` |
| `0xf2fea28e` | `depositToAssetManagement` | `IPOR_014` |
| `0xc461f51c` | `withdrawFromAssetManagement` | `IPOR_014` |
| `0xce367607` | `withdrawAllFromAssetManagement` | `IPOR_014` |
| `0x9dd267e6` | `transferToTreasury` | `IPOR_404` |
| `0xdb3454ea` | `transferToCharlieTreasury` | `IPOR_406` |
| `0x3659cfe6` | `upgradeTo` | `IPOR_014` (router) / `Ownable: caller is not the owner` (all 8 other proxies) |

`IPOR_014 = CALLER_NOT_OWNER` (source `IporErrors.sol:85`). Since `setAssetServices` is the only
way to inject a delegatecall target into the router's stETH/weETH branches, and
`setAmmGovernancePoolConfiguration` is the only way to move `ammStorage/ammTreasury/ammVault`,
the whole delegatecall-target class is owner-only. That closes the "arbitrary service injection"
trust-graph class: no unguarded path to the pointers, on top of S12/S13's "0 state-changing
unguarded" dispatch census.

## M-054 — CORRECTION to the standing caps fact (OBSERVED)

Router storage slot 1000008 (`AmmPoolsParams`, `mapping(address => (uint32,uint32,uint16))`),
read directly from the proxy at 26,704,677, word = `max | threshold<<32 | ratio<<64`:

| asset | maxLiquidityPoolBalance | autoRebalanceThreshold | treasury/AM ratio |
|---|---|---|---|
| USDC | 500,000,000 | 50 | 500 (5.00%) |
| USDT | 500,000,000 | 50 | 500 (5.00%) |
| stETH | 4,294,967,295 (uint32 max) | 1 | 10 (0.10%) |
| weETH | 4,294,967,295 (uint32 max) | 0 | 0 |

The brief's earlier line "`getAmmPoolsParams(stETH|weETH) = (uint32max, 50, 500)`" mixed two
pools: 50/500 are the **USDC/USDT** values. The stETH/weETH caps are uint32-max as recorded, but
their threshold/ratio are 1/10 and 0/0.

## M-055 — HYPOTHESIS (new open lead): the "USDC/USDT at cap" fact is not reproducible

S4 recorded `IPOR_304` (LIQUIDITY_POOL_BALANCE_IS_TOO_HIGH) for every USDT deposit down to
0.01e18 wad and inferred "the pool sits at its ceiling". With the ceiling now measured at
500,000,000 units against an LP of 92,583.78 (USDC) / 17,052.77 (USDT), the pools are 4 orders of
magnitude *below* the cap, and the deployed check
(`AmmStorage.addLiquidityInternal`: `_balances.liquidityPool + assetAmount <= cfgMaxLiquidityPoolBalance`,
both wad) cannot fire. So the earlier observation has another cause (stale block, unset storage on
that fork, or a different revert path) and the "at cap" note in the brief should be treated as
UNVERIFIED until re-measured. Not a finding either way: deposits-only DoS is already closed as
non-payable (M-016 class), and the cap check itself is owner-gated and unit-consistent.

## Method notes (binding)

- M-056 METHOD: `cast storage <addr> <slot>` with a bash `$((...))` slot overflows int64 and
  silently reads a *wrong* slot (or errors with `unexpected argument '-7'`). My first run read
  `AssetServices[stETH] = 0` that way. Always pass the base slot as **hex** and use the third
  positional OFFSET: `cast storage <addr> <hexbase> 0|1|2`.
- M-057 METHOD: `getAmmGovernancePoolConfiguration` returns `(address asset, uint256 decimals,
  address ammStorage, address ammTreasury, address ammVault, address ammPoolsTreasury,
  address ammPoolsTreasuryManager, address ammCharlieTreasury, address ammCharlieTreasuryManager)`
  — asset first. Decoding it as `(uint8, address×7)` prints the asset address as a huge integer.
- Sourcify v2 works for unlisted fields: `GET https://sourcify.dev/server/v2/contract/1/<addr>?fields=sources,compilation`
  (`match` is not a valid field selector; the response carries `match` anyway).

## Verdict

No payable finding. The trust graph is intact: every pointer resolves to code and to the
recorded contract, and every pointer is owner-gated. One recorded fact corrected (M-054) and one
recorded fact demoted to UNVERIFIED with a concrete re-measurement (M-055).
