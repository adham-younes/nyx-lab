# S85 — The emergency-close branch, read on deployed-era source; and the census `routed` flag is a lower bound

Tick **s58**, 2026-12-29T01:22Z–01:40Z (sandbox clock). Stage `post_window_readonly` (grant
`G-5c3e21e6a836` expired 2026-12-25T04:45Z; renewal is operator-held — `findings/RENEWAL-REQUEST.md`).
Chain access: `eth_call` / `eth_getCode` / `eth_getStorageAt` only. **No transaction, no fork, no gate
operation, no wrapper.** RPC `https://eth.drpc.org` (fallbacks blastapi / mevblocker), pins
**26,732,676 / 26,732,677 / 26,732,687 / 26,732,703 / 26,732,720 / 26,732,722**.

Unit of work (`s58`), the two items the brief carried after s57:
(a) fold `head-soap-four-pool.py` into the per-tick standing watch so `soap == 0` is an OBSERVATION;
(b) the service-side emergency-close branch — fee and price treatment — which had only ever been read
through a single `IPOR_014` revert (S84/M-303).

Harness (new): `findings/harness/standing-watch.sh` (one command, one snapshot dir, one verdict line)
and `findings/harness/emergency-close-branch.py`. Raw:
`findings/snapshots/watch-s58-20261229T0133Z/` (impl, wiring, pause, soap4, emergency, SUMMARY) and
`findings/snapshots/watch-s58-20261229T0122Z/` (close-service params, legacy pool config, router code).

```bash
env -u RPC -u NYX_RPC bash findings/harness/standing-watch.sh s58
# -> WATCH 0x197e8b2 | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0 emerg_not_owner=0
RPC=https://eth.drpc.org python3 findings/harness/emergency-close-branch.py
```

> **VERDICT — no payable candidate; S28 verdict unchanged.** The emergency-close branch is
> **owner-only** (4/4 `IPOR_014`), **oracle-priced** (mark, not the caller's `riskIndicatorsInput`),
> **fee-free** (the unwind branch is never entered for the owner), and it **never verifies a
> signature** — a documented admin capability, not an attacker surface. Along the way the S31
> full-pause census's static `routed=` column was falsified as a *lower bound*: the four
> `emergencyCloseSwaps*` selectors are routed on chain while its scan reports `routed=N`.

---

## 1. M-304 (OBSERVED, CORRECTION) — `emergencyCloseSwaps*` is routed; the census `routed` flag is a lower bound

First, a correction of this tick's own first probe (kept as the negative control): the canonical
`CloseSwapRiskIndicatorsInput` contains **`int256 baseSpreadPerLeg`** (`AmmTypes.sol`, deployed bundle),
so hashing the tuple with `uint256` in that slot yields a **wrong** selector —
`0x5de9e392` for `emergencyCloseSwapsStEth`, which the router rejects with `IPOR_012`
(`ROUTER_INVALID_SIGNATURE`). With the correct type the selector is `0xe4340da9`, and:

| selector | function | router `eth_call` from `0x…dEaD` |
|---|---|---|
| `0xe4340da9` | `emergencyCloseSwapsStEth(uint256[],uint256[],CSI)` | REVERT **`IPOR_014`** = `CALLER_NOT_OWNER` |
| `0xb0639519` | `emergencyCloseSwapsUsdc(…)` | REVERT **`IPOR_014`** |
| `0x4928bf86` | `emergencyCloseSwapsUsdt(…)` | REVERT **`IPOR_014`** |
| `0xfb4c5519` | `emergencyCloseSwapsDai(…)` | REVERT **`IPOR_014`** |
| `0x9606f781` | `closeSwapsStEth(address,uint256[],uint256[],CSI)` | REVERT `Address: low-level delegate call failed` (reaches the service) |
| `0xa5450264` / `0xef04a40e` / `0xd0aa46b1` | `closeSwaps{Usdc,Usdt,Dai}` | same shape (reaches the service) |

**The anomaly.** `full-pause-census.py` prints `routed=N` for all four `emergencyCloseSwaps*` rows,
and the four selector byte-strings are **absent from the deployed runtime** — 20,089 B,
`keccak256 = 0x8e260cd5a0cc0663f69f512c7c077d4f11054bb6bf9fec38334bd7eb7a4c85ce` (identical to
Sourcify's `onchainBytecode` for that impl) — by both the PUSH4/PUSH32 walk (242 constants, 148
unique) and a plain substring search. The same holds for `getIpTokenExchangeRate(address)`
`0x07b540e8`, which is **behaviorally routed** (returns `1.1632e18` for stETH through the proxy;
`IPOR_017` with `asset = 0`; and on the impl directly `Address: low-level delegate call failed`, i.e.
it delegates to a lens), yet is also absent from the runtime bytes. The Sourcify bundle for that impl
(`runtimeMatch: match`) *does* contain the source branch
(`} else if (sig == IAmmPoolsLens.getIpTokenExchangeRate.selector) {`, line 352) and its
`recompiledBytecode` is equally missing the constant, so this is not a stale-source artefact.

- OBSERVED: routing is decided **behaviorally** — `IPOR_012` = not routed, anything else = routed.
- OBSERVED: the static constant scan is a **lower bound** (148 of ≥149 routed selectors found) and
  produced a **false negative** on the four emergency selectors.
- UNKNOWN: the mechanism by which the deployed runtime dispatches a selector whose bytes it does not
  contain. Recorded as measured, not explained; it does not change any value-flow conclusion, because
  every routed/unrouted claim used below is behavioral.

Method rule (22): **never conclude "not routed" from a bytecode constant scan** — classify the revert
of an `eth_call` from an unprivileged EOA (`IPOR_012` vs `IPOR_014` vs `IPOR_015` vs a service error),
and re-derive the selector from the deployed-era struct types (`int256` in `RiskIndicatorsInputs`).

## 2. M-305 (OBSERVED) — the gate is the router's `_onlyOwner()`; the service has no caller check

Deployed-era source, first time pinned for this subsystem (Sourcify v2, chain 1, solc
`0.8.26+commit.8a97fa7a`):

| service | address | Sourcify status | files |
|---|---|---|---|
| stETH close (`AmmCloseSwapServiceStEthBaseV2`, `version()` = **2003**) | `0xa07f30cb9797b537f7bc4739477ab3a650292734` | `match` / runtime `match` | 61 |
| USDC close (`AmmCloseSwapServiceBaseV1`) | `0x9a9f60349e2da59250433276b3ef474f1f69f8e8` | `exact_match` | 58 |
| USDT close (`AmmCloseSwapServiceBaseV1`) | `0x11a02a63e9142ed929b9fd95357762fc7bab56f9` | `exact_match` | 58 |
| DAI close (`AmmCloseSwapServiceBaseV1`) | `0x735b3fbc2ea7fce1b4e17d9e50eceafe4e6fc3d9` | (same bundle family) | — |

This satisfies the S1 "pin the historical build" prerequisite **for the close-swap subsystem** (repo
HEAD `434327d` does not reproduce deployed bytecode; the Sourcify bundles do, modulo immutables).

The emergency entry point is a three-line wrapper:

```solidity
function emergencyCloseSwapsStEth(uint256[] memory payFixedSwapIds, uint256[] memory receiveFixedSwapIds,
                                  AmmTypes.CloseSwapRiskIndicatorsInput calldata riskIndicatorsInput)
    external override returns (…) {
    (closedPayFixedSwaps, closedReceiveFixedSwaps) = _emergencyCloseSwaps(payFixedSwapIds, receiveFixedSwapIds, riskIndicatorsInput);
}
// AmmCloseSwapServiceBaseV1:
function _emergencyCloseSwaps(uint256[] memory pf, uint256[] memory rf, …) internal returns (…) {
    (…) = _closeSwaps(msg.sender, pf, rf, riskIndicatorsInput);   // <-- msg.sender becomes the beneficiary
}
```

- OBSERVED: **no caller check anywhere in the service** for `emergencyCloseSwaps*`; no modifier, no
  `require(msg.sender == …)`. **CORRECTION to S84/M-303's phrasing** ("function-level gate, not merely
  the owner router guard"): the `IPOR_014` is emitted by the router's `_onlyOwner()` at
  `IporProtocolRouterEthereum.sol:314-328`, *before* the delegatecall. There is no second gate.
- INFERRED (from the S23/M-072 pattern, not measurable today because the book is empty): a direct call
  to the service cannot complete, because the first state write
  `AmmStorage.updateStorageWhenCloseSwap{PayFixed,ReceiveFixed}Internal` is `onlyRouter`, and it
  precedes `_transferTokensBasedOnPnlValue` in `_closeSwap{PayFixed,ReceiveFixed}` — the revert is
  atomic and no token moves.

## 3. M-306 (OBSERVED source + OBSERVED on chain) — the branch's fee and price treatment

**Price.** `_closeSwaps` reads the price once per leg from the oracle, never from the caller:
`IIporOracle(iporOracle).getAccruedIndex(block.timestamp, asset)` → `indexValue`, `ibtPrice`
(`AmmCloseSwapServiceBaseV1.sol:308`). The caller-supplied `riskIndicatorsInput` is consumed **only**
inside `SwapCloseLogicLibBaseV1.calculateSwapUnwindWhenUnwindRequired`, which is entered only when
`pnlValueStruct.swapUnwindRequired == true`.

**Fee.** `getClosableStatusForSwap` opens with

```solidity
if (closableSwapInput.account != OwnerManager.getOwner()) { … all threshold / maturity logic … }
return (AmmTypes.SwapClosableStatus.SWAP_IS_CLOSABLE, false);   // unwindRequired = false
```

and `account` is `msg.sender`, which a delegatecall through the router **preserves as the owner EOA**.
So for the owner the function returns `(SWAP_IS_CLOSABLE, false)` immediately:

- OBSERVED: `swapUnwindRequired = false` ⇒ `pnlValue = swapPnlValueToDate` (mark-to-market),
  `swapUnwindFeeLPAmount = swapUnwindFeeTreasuryAmount = 0` ⇒ **zero unwind fee**;
- OBSERVED: `RiskIndicatorsValidatorLib.verify()` is never reached ⇒ **no signature** is required on
  the emergency path (the message signer is irrelevant here, unlike `openSwap*`/`closeSwaps*`);
- OBSERVED: `beneficiary = msg.sender = owner` ⇒ the liquidation deposit is paid to the owner; the
  swap buyer receives `collateral ± mark PnL`, and `normalizePnlValue` caps the mark at ±collateral;
- OBSERVED: no maturity, tenor-window, threshold or leg-limit-per-caller check applies to the owner
  (only `payFixedSwapIds.length <= liquidationLegLimit`, which is 10).

**Deployed parameters (measured, not read from source):**

| parameter | stETH (immutable getters) | USDC / USDT / DAI (`getPoolConfiguration()`) |
|---|---|---|
| `unwindingFeeRate` | `500000000000000` (5e14 = 0.05 %/yr pro-rata) | `500000000000000` |
| `unwindingFeeTreasuryPortionRate` | `500000000000000000` (50 %) | `500000000000000000` |
| `liquidationLegLimit` | `10` | `10` |
| community threshold / window | 99.5 % (`995000000000000000`) / `3600` s | 99.5 % / `3600` s |
| buyer threshold / windows | 99.0 % (`990000000000000000`) / `86400`·`259200`·`259200` s | 99.0 % / `86400`·`259200`·`259200` s |
| `minLeverage` | `10000000000000000000` (10×) | `10000000000000000000` |
| unwind allowed after open (28 d) | `604800` s | `604800` s (60 d `5184000`, 90 d `7776000`) |
| `version()` | **2003** | getter absent (legacy ABI: 6 functions only) |

Every stETH figure above is an `eth_call` on the deployed service (`steth-close-extra.txt`), not a
source constant; the four assets agree on the fee rate, the treasury split, the leg limit and both
thresholds.

Positive control that the Sourcify bundle is the executed code: the six immutable getters on
`0xa07f30cb…` return exactly the addresses wired elsewhere — `asset` `0xae7ab9…fE84`, `ammStorage`
`0x08a8Ec03…97c6`, `ammTreasury` `0x63395EDA…eE4E`, `ammAssetManagement` `0xB8a45110…715E`, `spread`
`0x76876271…58fb`, `iporOracle` `0x421C69EA…6876` — and the legacy services return the same
`spread` (`0xac1c86ceacf03d5afc8b08a22fc38ec7c72338ed`) for all three pools, with DAI's
storage/treasury/AM `0xb99f2a02…`, `0xed7d74aa…`, `0x20e934c7…` (none of the three is in scope; read
only as context for the fee treatment).

**INFERRED (why this is not a finding).** The emergency branch is a **trust assumption, not an
attack surface**: only the owner (slot 1000000 = `0xD92E9F039E4189c342b4067Cc61f5d063960d248`) can
enter it, the price is the oracle mark (nothing caller-chosen is used), and the only asymmetry it
creates is that the owner settles **without** the 0.05 %/yr unwind fee that an ordinary closer pays —
i.e. the LP bears the unwind cost of an owner-initiated settlement. That is the documented meaning of
"emergency mode by Owner" in the interface NatSpec. It is an admin-privileged capability and therefore
out of scope for a payable bounty claim. **Forward-looking consequence: if a book re-opens, the
emergency path adds no new attacker-reachable surface**; the only change is the owner's fee waiver.

## 4. M-307 (OBSERVED) — the standing watch now measures `soap == 0` per tick

`findings/harness/standing-watch.sh` runs the four per-tick invariants into one snapshot dir and
prints one line. At 26,732,720–26,732,722 (run `watch-s58-20261229T0133Z`):

| invariant | reading | verdict |
|---|---|---|
| EIP-1967 impl slots (8 proxies) | all `SAME` | drift 0 |
| `getConfiguration()` 18 pointers + `AssetServices` 4 rows + 4 governance configs | all `SAME` | `WIRING GREEN` |
| pause census (76 state-changing selectors, 2 independent reads) | 24 paused / 52 not-paused, **0 DISAGREE** | unchanged since S31 |
| `soap` on all four pools (storage indicators + oracle, no lens) | **0 exactly**, two consecutive pins | exit gap 0 |
| ported vs lens rate | `dRate = 0` on all four pools, both pins (incl. the legacy `storedLP + ΔAM` decomposition) | MATCH |
| `emergencyCloseSwaps*` from `0x…dEaD` | 4/4 `IPOR_014` | `emerg_not_owner=0` |
| stETH exit wall | `1.964553594589233398` ipstETH = 7.527 % of LP (30.359427) | unchanged |
| stETH coverage | supply 26.099860015917816652, float 0.025628328806696185, AM 31.405568609486508795, LP 30.359426678917290777, 1.035303× | — |

The line to quote from now on is
`WATCH <block> | impl_drift=… wiring_drift=… soap_nonzero=… dRate_bad=… pause_disagree=… emerg_not_owner=…`
— every term is a measurement, and a non-zero term is the alarm.

## 5. Method notes (binding)

(22) a "not routed" verdict from a bytecode constant scan is a **lower bound**; classify the revert of
an `eth_call` from an unprivileged EOA instead (`IPOR_012` unrouted / `IPOR_014` owner / `IPOR_015`
paused / service error = routed).
(23) recompute a selector from the **deployed-era struct types** before declaring anything unrouted —
`int256` vs `uint256` in one field changes all four emergency selectors, and the failure mode is a
convincing `IPOR_012`.
(24) an `owner`-branch short-circuit in `getClosableStatusForSwap` is what makes the emergency close
fee-free and signature-free; when a fee question is asked about a branch, read which *caller identity*
the branch is evaluated with (delegatecall preserves `msg.sender`).
(25) pin the deployed-era source with Sourcify before reasoning about a branch — repo HEAD is not the
deployed code (S1), and for this subsystem the bundles are `match`/`exact_match` at solc 0.8.26.

## Run integrity

| run | calls | failures |
|---|---|---|
| `standing-watch.sh s58` (impl + wiring + pause + soap4 + emergency) | ~430 | 0 (after the RPC retry layer) |
| `emergency-close-branch.py` (5 pins) | 60 | 0 |
| legacy `getPoolConfiguration()` decode (3 services) | 3 | 0 |
| Sourcify fetches (3 services + 1 ABI) | 4 | 0 |

RPC notes: drpc 403 on `eth_getCode` once and 429 on bursts; blastapi 429 on bursts. A 3-endpoint
retry (drpc → blastapi → mevblocker, 2 s backoff) is now inside `emergency-close-branch.py`; the
watch script needs `env -u RPC -u NYX_RPC` if a stale `RPC` is exported in the shell.
