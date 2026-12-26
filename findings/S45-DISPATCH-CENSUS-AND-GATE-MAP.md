# S45 — BYTECODE DISPATCH CENSUS + GATE MAP (7 in-scope impls)

Tick 2026-12-26T05:27Z. Stage `post_window_readonly` (grant `G-5c3e21e6a836` expired 2026-12-25T04:45Z).
Unit of work: **s19_dispatch_census** — replace the ABI-derived write census (S11/S12 used the Sourcify
*ABI*) with a **bytecode-derived** one on all 7 in-scope treasury/storage implementations, and use it to
answer the one item the brief still carries as open: *"the freeze mechanism is confirmed but its
reachability is not"*.
Read-only: `eth_getCode` / `eth_getStorageAt` / `eth_call` (pin **26,712,423**, second pass 26,712,426).
**No transaction, no fork, no gate operation, no wrapper.** Foundry absent again; the harness is pure
`urllib` + `pycryptodome`.

| file | what |
|---|---|
| `findings/harness/treasury-write-census.py` | the census (new this tick) |
| `findings/snapshots/twc-20261226T0530Z/census.raw.txt` | full run, pin 26,712,423 |
| `findings/snapshots/twc-20261226T0530Z/gate-disambiguation.raw.txt` | caller-matrix probes, pin 26,712,426 |
| `findings/snapshots/twc-20261226T0530Z/code-only-attribution.raw.txt` | constant → origin attribution |
| `findings/snapshots/twc-20261226T0530Z/site-roles.raw.txt` | site windows (EQ / MSTORE) per constant |
| `findings/snapshots/twc-20261226T0530Z/error-abi-check.raw.txt` | ABI `error` entries per impl |
| `findings/snapshots/twc-20261226T0530Z/4byte-leftovers.raw.txt` | 4byte name resolution |
| `findings/snapshots/twc-20261226T0530Z/code/*.hex` | cached runtime code (offline re-analysis) |

> **VERDICT — OBSERVED:** on every one of the 7 in-scope treasury/storage impls the deployed dispatch
> table is **exactly** the Sourcify ABI (0 ABI-only, 0 unattributed dispatch keys); **no non-view function
> of any impl executes for an unprivileged EOA** — every one reverts with an explicit gate string; the
> constants that are not ABI functions are all either solc runtime selectors, outgoing-call selectors,
> or numeric literals, and none is dispatchable (each reverts with *empty* data, identical to the
> `0xdeadbeef` control, i.e. the impls have **no fallback**). The two asset-management bookkeeping
> updaters on the legacy storages are gated on the **treasury** as caller (`IPOR_013`), not on the router
> (`IPOR_008`) — a distinct trust edge, measured, not attacker-reachable. **No payable candidate; S28 stands.**

---

## 1. Method, and the controls that make it a measurement

For each proxy: read the EIP-1967 impl slot at the pin, `eth_getCode` the **impl** (never the proxy stub),
harvest every 4-byte constant (`PUSH4 0x63`, and the 0.8.x `PUSH32` left-aligned form
`0x7f <sel><28 zero bytes>`), then:

1. **ABI ⊂ code** — keccak every Sourcify v2 ABI function signature and check it is present in the
   constant set (and the reverse: ABI entries whose constant is absent = dead ABI entries);
2. **dynamic reachability** — `eth_call` the **proxy** with the bare selector (plus zero words for static
   args, or a correct ABI encoding where zero-priming is not a valid encoding) **from
   `0x000000000000000000000000000000000000dEaD`**, and classify the revert:
   `Error(string)` → `IPOR_xxx` / OZ string, `Panic(code)`, custom 4-byte selector, or empty;
3. **controls in the same run** — `0xdeadbeef` (unknown selector) must produce an *empty* revert, and
   `getVersion()` must return data. Without those two the "reverted" cells prove nothing.

`getVersion()` returned `0x07d3` (BaseV2 treasury, 2003), `0x07d0` (legacy treasury / legacy storage,
2000), `0x07d1` (BaseV1 weETH storage, 2001) on all four-and-three probes.
`0xdeadbeef` returned **REVERT_EMPTY** on all 7 proxies ⇒ no fallback anywhere in the family.

## 2. M-163 — OBSERVED: deployed dispatch ≡ Sourcify ABI, 7/7

| impl | family | code | ABI fn | present in code | ABI-only | code-only constants |
|---|---|---|---|---|---|---|
| `0x30ae182c…` treasEth | AmmTreasuryBaseV2 | 12,812 B | 25 | **25** | 0 | 12 |
| `0xb1c0ccb1…` treasWeEth | AmmTreasuryBaseV2 | 12,812 B | 25 | **25** | 0 | 12 |
| `0x866d6c95…` treasUsdc | AmmTreasury (legacy) | 13,027 B | 22 | **22** | 0 | 10 |
| `0xabcb3ad4…` treasUsdt | AmmTreasury (legacy) | 13,027 B | 22 | **22** | 0 | 10 |
| `0x91c35e8e…` storUsdc | AmmStorage (legacy) | 24,312 B | 40 | **40** | 0 | 7 |
| `0x622827f7…` storUsdt | AmmStorage (legacy) | 24,312 B | 40 | **40** | 0 | 7 |
| `0x4f4f1613…` storWeEth | AmmStorageBaseV1 | 24,117 B | 26 | **26** | 0 | 5 |

The impl slots are unchanged from S1/S27 (no upgrade since last pin). `getImplementation()` on every proxy
returns the same impl, and `owner()` is still `0xD92E9F03…D248` on all 7.

**Also OBSERVED (new):** an ABI entry can be **dead code** — `AssetMismatch(address,address)`
(`0x4e83a9b9`) is in the BaseV2 treasury ABI and in neither impl's constant set, so it can never be
reverted. ABI presence is therefore not evidence of reachability in either direction; this tick uses the
bytecode set, and the dynamic probe, as independent witnesses.

## 3. M-164 — OBSERVED: zero non-view function executes for an unprivileged EOA (7/7 impls)

Every non-view ABI function on all 7 impls reverted from `0x…dEaD`:

| error seen | functions |
|---|---|
| `Ownable: caller is not the owner` | `renounceOwnership`, `transferOwnership`, `unpause`, `upgradeTo`, `upgradeToAndCall`, `addPauseGuardians`, `removePauseGuardians`, `postUpgrade`, legacy `grantMaxAllowanceForSpender`, legacy `revokeAllowanceForSpender` |
| `IPOR_007` | `confirmTransferOwnership` |
| `IPOR_008` | every `*Internal` mutator: `depositToAssetManagementInternal`, `withdrawFromAssetManagementInternal`, `withdrawAllFromAssetManagementInternal` (treasuries); `addLiquidityInternal`, `subtractLiquidityInternal`, `updateStorageWhen{OpenSwap,CloseSwap,TransferToTreasury,TransferToCharlieTreasury,DepositTo,WithdrawFromAsset}*Internal` (legacy storage) |
| `IPOR_011` | legacy treasury `pause()` |
| custom `0x52b449f3` = `CallerNotPauseGuardian(string,address)` | BaseV2 treasury `pause()` |
| custom `0x83849d95` = `CallerNotIporProtocolRouter(string,address)` | BaseV1 (weETH) storage `updateStorage*` |
| `Initializable: contract is already initialized` | `initialize` everywhere |
| empty revert | none after correct encoding (see below) |

**Two cells were inconclusive in the first pass** (`addPauseGuardians(address[])`,
`upgradeToAndCall(address,bytes)` — zero-primed dynamic args are not a valid encoding) and are now closed
with correct ABI encodings: `addPauseGuardians([])` → `Ownable: caller is not the owner` on both the
BaseV2 treasury and the legacy storage; `upgradeToAndCall(address(0),"")` → `Ownable: caller is not the
owner`. No cell on any impl remains "reverted without an identified gate".

## 4. M-165 — OBSERVED: the gate map (which contract each updater trusts)

Caller-matrix `eth_call` on the legacy USDC storage (`0xB3d1c1aB…`), selector
`updateStorageWhenDepositToAssetManagement(uint256,uint256)` with args `(1000,1000)`:

| caller | result |
|---|---|
| `0x…dEaD` (EOA) | revert `IPOR_013` |
| router `0x16d10400…` | revert `IPOR_013` |
| treasury `0x13700035…` (`miltonDeprecated()`) | **returns `0x` — executes** |
| `josephDeprecated()` `0xc52569b5…` | revert `IPOR_013` |

`updateStorageWhenWithdrawFromAssetManagement(uint256,uint256)` behaves the same (`IPOR_013` from EOA).
Sibling `updateStorageWhenCloseSwap*Internal` / `updateStorageWhenOpenSwap*Internal` revert `IPOR_008`
(from any caller), and the legacy treasury's own `depositToAssetManagementInternal(uint256)` reverts
`IPOR_008` for an EOA while **the router gets past it** and hits `CUSTOM0x182b250f` (a downstream error
raised after the caller check, from the out-of-scope management leg).

So the trust edges in scope are:

```
EOA/attacker --X--> router (owner-gated setters)          :  IPOR_014 / Ownable
attacker     --X--> treasury  (all mutators)              :  IPOR_008   [router only]
attacker     --X--> storage   (swap/liquidity updaters)   :  IPOR_008   [router only]
attacker     --X--> storage   (AM bookkeeping updaters)   :  IPOR_013   [treasury only]
router       ------> treasury ------> storage(AM updaters) :  design path
```

`IPOR_013` is a *second*, distinct gate: the two asset-management bookkeeping updaters on the legacy
storages (and, per S41, their absence on the pre-18.5 M generation) trust the **treasury proxy address**,
not the router. **Impact measured: none.** No function exists that lets a non-treasury caller reach them
(EOA, router and Joseph all revert `IPOR_013`), and the treasury's own entry to them is router-gated.
Recorded so a later tick does not "discover" it as an unguarded `Internal` function.

## 5. M-166 — OBSERVED: constant harvest is complete and every non-ABI constant is inert

Code-only constants per impl (12/12/10/10/7/7/5) are fully attributed —

* **solc runtime**: `0x08c379a0` `Error(string)`, `0x4e487b71` `Panic(uint256)`, `0xffffffff` (selector
  mask), `0xc2d41601` `assetDecimals()`;
* **own custom error**: `0x52b449f3` `CallerNotPauseGuardian`, `0x83849d95` `CallerNotIporProtocolRouter`;
* **outgoing calldata to the out-of-scope ERC-4626 AM vault** (present in both Fusion vault ABIs):
  `0x095ea7b3` `approve`, `0x6e553f65` `deposit(uint256,address)`, `0x70a08231` `balanceOf`,
  `0xdd62ed3e` `allowance`, `0xb460af94` `withdraw`, `0xba087652` `redeem`, `0xce96cb77` `maxWithdraw`,
  `0x12065fe0` `getBalance()`;
* **real dispatch keys my first heuristic missed** and 4byte resolved: `0x4f1ef286`
  `upgradeToAndCall`, `0x715018a6` `renounceOwnership`, `0x6bd50cef` `getConfiguration`, `0xaaf10f42`
  `getImplementation`, `0x3659cfe6` `upgradeTo`, `0x7f7fa13e` `getSwapIds`, `0xe9c12eb1`
  `getSwapsReceiveFixed`, `0x8129fc1c` `initialize`, `0xcc29516a` `confirmTransferOwnership`;
* **numeric literals**: `0x01e13380` = **31,536,000** (= 1 year in seconds) among others.

**INFERRED (bounded):** the 13 residual constants with no name (e.g. `0x5b5661d1`, `0x4b9d36d2`,
`0x72d486db`, `0xdb4216bf`, `0x4fe7d9fd`, `0x6c2c986e`, `0x93127f21`, `0xb987c209`, `0x0223343f`,
`0x09ecf77f`, `0x4f67bbf8`, `0x88cd0fc0`) are calldata-building constants for out-of-scope legacy
calls or numeric constants: every one of them, called on its own proxy from the EOA, reverts with
**empty** data — the exact signature of the `0xdeadbeef` control — and the impls have no fallback, so a
selector reached by dispatch cannot produce an empty revert unless its body does. They are recorded
**UNKNOWN-but-inert**, not as hidden entry points; the stronger statement "no fallback exists" is the one
that carries the weight, and it is a direct measurement.

**HARNESS TRAP (binding):** (a) a `PUSH4` harvest is over-inclusive — `PUSH4` is any uint32 literal, so
`0x01e13380` (31,536,000) appears as a "selector"; (b) an **EQ-only** role heuristic **undercounts**
dispatch keys, because solc orders many dispatchers with `GT` binary search (`22/25`, `19/22`, `33/40`,
`23/26` in `site-roles.raw.txt`); do not present those counts as a completeness proof — use the
ABI-set intersection plus the no-fallback control instead.

## 6. Answer to the standing open item: reachability of the freeze inputs

The brief carried: *"the freeze mechanism (`AmmTreasuryBaseV2.getLiquidityPoolBalance` → `toUint256`) is
confirmed but its reachability is not."* This tick measures the reachability direction:

* **OBSERVED:** `getLiquidityPoolBalance()` is a **public view** on both BaseV2 treasuries and returns
  `30.337081729087018174` (stETH treasury, pin 26,712,423) and `0.486320372188819783` (weETH treasury).
  The weETH value equals the pool float and the LP bucket exactly (S28/M-090: `0.486320372188819783`),
  so the getter is the treasury's own asset balance, not a stale bucket.
* **OBSERVED:** the only functions on those treasuries that can move the asset-management leg are
  `depositToAssetManagementInternal(uint256)`, `withdrawFromAssetManagementInternal(uint256)`,
  `withdrawAllFromAssetManagementInternal()` — all `IPOR_008` from a non-router caller (§3), and the
  legacy equivalents are `IPOR_008`/`IPOR_013` (§4).
* **INFERRED:** an unprivileged account cannot move the value that feeds the freeze computation; the
  only in-scope writer is the router, whose own entry points are signer/owner-gated (S8/M-009). The
  freeze path is therefore reachable **only** from an authorised frame — matching S11/M-019's conclusion,
  now from bytecode rather than from ABI reading.

## 7. What this does NOT prove (anti-overclaim)

* It is a **negative** result. It cannot make a finding payable; it removes three residual "maybe there is
  an unguarded entry" doubts (hidden selector, ABI-vs-code drift, `Internal`-suffix without gate).
* `eth_call` executes against live state with *zero* arguments; "reverts with a gate" is a statement about
  that call shape. A function whose gate sits *after* an argument-dependent branch could look differently
  with non-zero args — the caller-matrix in §4 was run with non-zero args `(1000,1000)` and still hit
  `IPOR_013` first, which is why §4 is quoted as a measurement rather than an inference.
* 13 constants remain unnamed (§5). They are inert by measurement, not by identification.

## 8. Verdict and queue

* **s19_dispatch_census DONE.** M-163 … M-166 OBSERVED; S28's "no payable candidate" verdict unchanged.
* No new surface, no payable candidate. Execution stays paused (post-window); renewal is operator-held
  (`findings/RENEWAL-REQUEST.md`).
* Queued next: the remaining standing read-only probes at the next pin (`freeze-margin-mechanism-probe.py`,
  `upgrade-watch-pin.py`, `full-pause-census.py`, `wiring-watch-pin.py`, `stake-flow-privilege-probe.py`);
  static review re-opens only on a scoreboard trigger (i)–(ix).
