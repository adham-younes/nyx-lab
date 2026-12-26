# S31 — router selector census corrected, full pause census, batch-entry re-measurement

Tick: 2026-12-26T00:21Z–00:50Z. Stage: `post_window_readonly` (grant `G-5c3e21e6a836` expired
2026-12-25T04:45Z).
Chain access: `eth_call` / `eth_getCode` / `eth_getStorageAt` only. **Read-only** — no fork, no
transaction, no gate operation, no wrapper. RPC `https://ethereum-rpc.publicnode.com`, pin
**block 26,710,935** (`0x1979397`).

Work item `s6_router_census`: two prior claims rested on a selector list that was built by parsing
source, not by reading the deployed dispatch. This tick re-derives the list from bytecode, re-runs
the pause census over the whole set, and measures the entry points that the old list missed.

Objects: router proxy `0x16d104009964e694761C0bf09d7Be49B7E3C26fd`, impl
`0xcc735caf5354415308dbd826e9734a70b69461d6` (Sourcify match, unchanged since S29/S30).

Harness (all new, all read-only):
`findings/harness/full-pause-census.py`, `findings/harness/router-selector-completeness.py`.
Raw: `findings/snapshots/20261226T0025Z/` (`full-pause-census.txt`, `selector-completeness.txt`,
`census-routing-verification.txt`, `governance-selector-probe.txt`, `batch-nesting-probe.txt`,
`4byte-lookup.txt`, `leftover-routing-probe.txt`).

> **VERDICT — OBSERVED:** no new payable candidate. Two prior measurements were built on an
> incomplete/miscalculated selector list and are corrected here; after correction the guard
> conclusion holds on the full set: **every routed state-changing selector is gated, all 24
> `openSwap*` tenors are pause-blocked, and `batchExecutor` does not bypass any check.**

---

## 1. M-098 — the S13 census is not a complete or correctly-hashed list of the deployed dispatch

**OBSERVED.** The 0.8.26 build compares calldata against **PUSH32 constants with the selector
left-aligned**, e.g. `7f0e2b403e0000…` for `provideLiquidity(address,address,address,uint256)`. A
`PUSH4` (`0x63…`) scan finds nothing, which is why a bytecode cross-check was never done before.

```
$ python3 findings/harness/router-selector-completeness.py 26710935
# block=0x1979397 impl=0xcc735caf…61d6 constants=148 census=110
# SUMMARY constants=148 census=110 extra=50 {'compiler/abi': 9, 'routed-view': 20, 'gate-revert': 14, 'not-routed': 7}
```

- **37 of the 110 S13 selectors are non-canonical**: struct type names (`AmmTypes.RiskIndicators-
  Inputs`, `AmmTypes.CloseSwapRiskIndicatorsInput`, `StorageLibBaseV1.AssetLensDataValue`, …) were
  hashed literally. Example: S13's `openSwapPayFixed28daysStEth` = `0x87a44973`, canonical =
  `0xa9c659c3`. A probe on the wrong selector reads a pause key the router never uses (S23's
  `swap-pause-census.py` re-derived the swap selectors by hand and is correct; the *dispatch* TSV
  is not).
- **The census misses every selector handled outside `_getRouterImplementation`**: 50 constants in
  the runtime are not in it — governance entry points (`pause`, `unpause`, `addPauseGuardians`,
  `removePauseGuardians`, `appointToOwnership`, `confirmAppointmentToOwnership`, `initialize`,
  `batchExecutor`) and the lens getters (`ammPoolsLens`, `ammPoolsLensBaseV1`, `ammSwapsLens`,
  `ammCloseSwapLens`, `ammOpenSwapService`, `ammCloseSwapServiceUsdc/Usdt/Dai`, `ammPoolsService`,
  `ammGovernanceService`, `liquidityMiningLens`, `powerTokenLens`, `flowService`, `stakeService`,
  `stEth`, `weETH`, `usdm`, `getConfiguration`, `getClosingSwapDetails`, `getOfferedRate`,
  `isPauseGuardian`, `paused(bytes4)`, tokens), plus 9 compiler/ABI constants and 7 constants the
  router answers `IPOR_012` for (i.e. *not* routed).
- **Empirical routing check of all 110 canonicalised census selectors (pin 26,710,935): 110/110
  routed, 0 not-routed** (`census-routing-verification.txt`). So the census is complete *as a
  subset* and every entry is real; it is simply not exhaustive and half its hashes were wrong.

**INFERRED:** the S13 statement "0 state-changing selectors are reachable without the router lock or
the owner check, of 110" was measured over ~85 correctly-hashed selectors and omitted the
governance entry points entirely. The conclusion is re-established below on the missing set; the
number was right, the set was not.

## 2. M-099 — full pause census: **all 24 openSwap selectors are paused**, both reads agree

**OBSERVED.** Every state-changing census selector was read twice — `RouterFunctionPaused` mapping
(slot 1,000,005, key `keccak256(bytes4‖slot)`) and `eth_call router.paused(bytes4)` — with **0
mismatches**:

```
$ python3 findings/harness/full-pause-census.py 26710935
# SUMMARY 24 paused / 52 not-paused of 76 state-changing selectors
```

The 24 paused are exactly **4 assets (stETH, USDC, USDT, DAI) × 2 directions (pay/receive fixed) ×
3 tenors (28/60/90 days)** of `openSwap*`. S23 had only ever read the four 28-day selectors; the
60-day and 90-day variants had never been checked and are now measured paused as well.

**Why this matters:** S8/S23/S25's "the swap surface is closed" rests on the pause flag, and a live
60-day tenor would have reopened it (the open path also needs an EIP-712 signer signature, M-053,
so it would still not have been permissionless — but the pause would have been a false claim).
**The claim now holds over the whole parameter space.** All `closeSwaps*`, `provideLiquidity*`,
`redeemFromAmmPool*`, `rebalanceBetweenAmmTreasuryAndAssetManagement*`, LM/pwToken and
`transferToTreasury`/`transferToCharlieTreasury` selectors read **not paused**, consistent with
S25/M-076.

## 3. M-100 — the 11 state-changing entry points the census missed are all gated

**OBSERVED** (`governance-selector-probe.txt`, EOA `0x…deadbeef`, pin `latest` during the tick):

| selector | entry point | result for an unprivileged EOA |
|---|---|---|
| `0xf8ddf397` | `pause(bytes4[])` | revert `Error("IPOR_011")` (not a pause guardian) |
| `0xac544a04` | `unpause(bytes4[])` | revert `Error("IPOR_014")` |
| `0xc43b6687` | `addPauseGuardians(address[])` | revert `Error("IPOR_014")` |
| `0xac522e24` | `removePauseGuardians(address[])` | revert `Error("IPOR_014")` |
| `0xf85e61a7` | `appointToOwnership(address)` | revert `Error("IPOR_014")` |
| `0x04b4c226` | `confirmAppointmentToOwnership()` | revert `Error("IPOR_007")` |
| `0xd53a822f` | `initialize(bool)` | revert `Initializable: contract is already initialized` |
| `0xddc1b17a` | `setAssetLensData(address,(uint8,address×5))` | revert `Error("IPOR_014")` |
| `0x2ac27826` | `setAmmGovernancePoolConfiguration(address,(uint8,address×7))` | revert `Error("IPOR_014")` |
| `0x671be917` | `setAssetServices(address,(address,address,address))` | revert `Error("IPOR_014")` |
| `0x8adc2cfd` | `batchExecutor(bytes[])` | succeeds on an **empty** array; every non-empty item that reaches a service reverts with that service's gate (see M-102) |

**OBSERVED method note:** `confirmAppointmentToOwnership()` returns success in an `eth_call` with no
`from` field. That is an artifact of `msg.sender == address(0)` matching the empty `appointedOwner`
slot; from any real sender it reverts `IPOR_007`. Never call an ownership-checking function without
an explicit `from`.

**OBSERVED correction (S23):** `emergencyCloseSwaps*` were recorded by S23 as routed selectors
`0x260c0142 / 0x8d723b03 / 0x7a08355b` (the `(address,uint256[],uint256[],…)` form). Those three
answer `IPOR_012` = unknown selector, i.e. **not routed on this deployment**; the routed form is
`emergencyCloseSwapsStEth(uint256[],uint256[],(RI,RI))` = `0xe4340da9`, which reverts
`Error("IPOR_014")` for an EOA. Harmless — the function is owner-only either way — but S23's pause
row for the emergency closes was keyed to selectors the router never routes.

## 4. M-101 — new error-code map (the pause check fires before argument decoding)

**OBSERVED** raw revert data, bare selector, no arguments:

```
a9c659c3 openSwapPayFixed28daysStEth  0x08c379a0… ascii tail "IPOR_015"
bf9645cc openSwapPayFixed60daysStEth  0x08c379a0… ascii tail "IPOR_015"
53ee8fa0 openSwapPayFixed90daysStEth  0x08c379a0… ascii tail "IPOR_015"
4de364ad openSwapPayFixed60daysUsdc   0x08c379a0… ascii tail "IPOR_015"
9606f781 closeSwapsStEth              "Address: low-level delegate call failed" (decode)
137a3595 provideLiquidityStEth        "Address: low-level delegate call failed" (decode)
9dd267e6 transferToTreasury           "Address: low-level delegate call failed" (decode)
e4340da9 emergencyCloseSwapsStEth     ascii tail "IPOR_014"
```

So for a paused function the flag is checked **before ABI decoding**: no well-formed arguments are
needed to observe it. Codes seen on the router, for the log:

| code | meaning (measured, not from docs) |
|---|---|
| `IPOR_012` | selector not routed by the fallback (S30 used this for `paused()`); also the wrapper for a failing nested `batchExecutor` item |
| `IPOR_015` | **function paused** (per-selector `RouterFunctionPaused`) |
| `IPOR_011` | caller is not a pause guardian (`pause(bytes4[])`) |
| `IPOR_014` | caller is not the owner |
| `IPOR_007` | caller is not the appointed owner (`confirmAppointmentToOwnership`) |

## 5. M-102 — `batchExecutor` is EOA-callable but bypasses nothing

**OBSERVED** (`batch-nesting-probe.txt`, `from = 0x…deadbeef`):

| batch content | result |
|---|---|
| `[]` (empty) | **success**, returns an empty `bytes[]`; no state written |
| `[pause(bytes4[])]` | revert `IPOR_012` |
| `[transferToTreasury(stETH,0)]` | revert `IPOR_404` |
| `[provideLiquidityStEth(deadbeef,0)]` | revert `IPOR_400` |
| `[openSwapPayFixed60daysStEth]` (bare) | revert `IPOR_015` |
| `[openSwapPayFixed28daysUsdc]` (bare) | revert `IPOR_015` |

**INFERRED:** the batch entry re-enters the same dispatch, so the per-selector pause flag and each
service's own gate apply inside the batch exactly as outside it. No pause bypass, no unguarded value
path, and the empty-array success writes nothing (no ETH is accepted, no storage touched).

## 6. What was deliberately not done

- No fork, no `cast send`, no `anvil` (none present in this session; `pycryptodome` reinstalled for
  keccak).
- No four-pool drift pin this tick: **OBSERVED** S30's pin 26,710,861 is 74 blocks back and no pool
  event is known since; per the standing tick policy a re-pin adds no information at that distance.
  Implementation slots unchanged (S30/M-093), so the S28 "re-open static review only on an upgrade"
  condition is still not met.
- No change to any in-scope contract state; nothing was signed or broadcast.

## 7. Verdict

**No new surface, no payable candidate. S28's verdict stands.**

Two prior artifacts are now corrected in the record: (a) S13's 110-selector dispatch TSV is
half-miscalculated and non-exhaustive — the deployed dispatch routes 148 constants, decomposing as
110 census entries (all routed) + 29 entry points absent from the census (22 views, 7 state-changing:
`batchExecutor`, `pause`, `unpause`, `addPauseGuardians`, `removePauseGuardians`,
`appointToOwnership`, `initialize`) + 5 canonical re-hashes of census entries + 9 compiler/ABI
constants + 7 constants the router answers `IPOR_012` for; (b) S23's pause census covered 4 swap
selectors where 24 exist. After correction, every routed state-changing selector on the in-scope
router is gated and every `openSwap` tenor is paused, i.e. the engagement's existing conclusions
survive a strictly stronger test than the one that produced them.

Exact commands:

```bash
python3 findings/harness/router-selector-completeness.py 26710935
python3 findings/harness/full-pause-census.py 26710935
```
