# S86 — M-304's route mechanism: the router is now an EXACT compile match, the emergency selectors
# were wrong, and M-310 is RESOLVED (solc stores dispatch constants as two's complements)

Tick s59 (sandbox clock 2026-12-29T01:4xZ). Stage `post_window_readonly` (grant `G-5c3e21e6a836`
expired 2026-12-25T04:45Z; renewal is operator-held, `findings/RENEWAL-REQUEST.md`). **Read-only tick:
`eth_call` / `eth_getCode` / `eth_getStorageAt` + Sourcify fetch + a local solc 0.8.26 compile. No
transaction, no fork write, no gate operation, no wrapper.** In-scope targets only (router
`0x16d1…26fd` and its implementation `0xcc735caf…`).

## 0. The watch (one command, quoted verbatim)

```
env -u RPC -u NYX_RPC bash findings/harness/standing-watch.sh s59
WATCH 0x197e8df | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0 emerg_not_owner=0
stETH supply=26.099860015917816652 float=0.025628328806696185 AM=31.405566996181620559 LP=30.359425065612402547 coverage=1.035303x rate=1.163202601358656974
weETH supply=0.438684912160995870 float=0.486320372188819783 AM=0.000000000000000000 LP=0.486320372188819783 coverage=1.000000x rate=1.108586957762390199
USDC  supply=70196.480104 float=2750.208094 AM=90575.353430 LP=92616.922043 surplus=708.639481 coverage=1.007651x
USDT  supply=12839.637171 float=751.222950 AM=17202.718316 LP=17055.355376 surplus=898.585890 coverage=1.052686x
# SUMMARY 24 paused / 52 not-paused of 76 state-changing selectors; 7 not present in impl compare set
WIRING GREEN - every pointer matches the S2/S20 baseline
```

Every term zero ⇒ no drift, no SOAP, no pause disagreement, no wiring change, emergency branch still
owner-only. Raw: `findings/snapshots/watch-s59-20261229T0142Z/`. The s58 line was
`WATCH 0x197e8b2 | …` with the same six zeros; the only change between the two pins is the block.

## 1. M-308 (OBSERVED) — the router implementation is an **exact** compile match, first in the engagement

S1 recorded "repo HEAD does not reproduce deployed bytecode (0/11 exact match)" and S85 pinned the
close-swap services by Sourcify `match`. This tick closes that gap for the router itself, by
recompiling the verified bundle's own `stdJsonInput` with the pinned compiler.

```bash
curl -s "https://sourcify.dev/server/v2/contract/1/0xcc735caf5354415308dbd826e9734a70b69461d6?fields=all" \
  -o /tmp/router-sourcify.json                                  # 856,765 B bundle
curl -s -o /tmp/solc-0.8.26 \
  https://binaries.soliditylang.org/linux-amd64/solc-linux-amd64-v0.8.26+commit.8a97fa7a
# outputSelection: evm.deployedBytecode.{object,immutableReferences}; solc --standard-json < stdin
python3 /tmp/cmp_router.py                                      # masking + diff (see §7)
```

| measurement | value |
|---|---|
| bundle `runtimeMatch` | **`match`**, solc **0.8.26+commit.8a97fa7a**, optimizer **runs=1000000**, **viaIR=true**, evmVersion **cancun**, 43 sources |
| live `eth_getCode` of impl | **20,089 B**, `sha256` prefix **8c304de5d45c8598…** |
| Sourcify `runtimeBytecode.onchainBytecode` | 20,089 B, **byte-identical to live** |
| my recompile of the bundle's own `stdJsonInput` | **20,089 B** |
| diff after masking the 68 immutable words | **32 bytes, all at offsets 20,046–20,077** — i.e. inside the 53-byte CBOR metadata tail (starts 20,036) |

**OBSERVED ⇒ the deployed router runtime is exactly the verified source** (only the metadata IPFS hash
differs). Two consequences:

1. Every structural statement about `IporProtocolRouterEthereum._getRouterImplementation` in S85/M-305
   is now anchored to the executed code, not to a `match`-grade approximation.
2. The dispatch mechanism is read, not inferred: `IporProtocolRouterAbstract.fallback(bytes)` →
   `_delegate(_getRouterImplementation(msg.sig, SINGLE_OPERATION))` → `implementation.functionDelegateCall(msg.data)`;
   `_getRouterImplementation` is one `if/else if` chain of `sig == X.selector`, with
   `_checkFunctionSigAndIsNotPause(sig, X)` = `sig == X && paused[sig] == 0` (`AccessControl.sol`),
   `_onlyOwner()` = `owner == msg.sender` ⇒ `IPOR_014`, and the terminal
   `revert(IporErrors.ROUTER_INVALID_SIGNATURE)` ⇒ **`IPOR_012`**.
   ⇒ **`IPOR_012` means unrouted; anything else means the selector was matched.** (Method note (22)
   from S85 is confirmed against code, not just behaviour.)

## 2. M-309 (OBSERVED, CORRECTION) — the canonical emergency selectors, from the compiler's own table

S85/M-304 quoted `0x8e260cd5…` for the emergency family and reported that a hand-built `uint256`-form
selector "hashes to `0x5de9e392` (`IPOR_012`)". Both are wrong: `AmmTypes.CloseSwapRiskIndicatorsInput`
is a **nested** struct —

```solidity
struct CloseSwapRiskIndicatorsInput { RiskIndicatorsInputs payFixed; RiskIndicatorsInputs receiveFixed; }
struct RiskIndicatorsInputs { uint256; uint256; uint256; int256; uint256; uint256; uint256; bytes; }   // 8 fields
```

— so the canonical signature carries **two nested tuples of 8 fields**, not one tuple of 6 `int256`.
Taken from `evm.methodIdentifiers` of the same compilation (no hand arithmetic):

| function | selector |
|---|---|
| `emergencyCloseSwapsStEth(uint256[],uint256[],((u,u,u,i,u,u,u,bytes),(u,u,u,i,u,u,u,bytes)))` | **0xe4340da9** |
| `emergencyCloseSwapsUsdt(…)` | **0x4928bf86** |
| `emergencyCloseSwapsUsdc(…)` | **0xb0639519** |
| `emergencyCloseSwapsDai(…)` | **0xfb4c5519** |
| `getIpTokenExchangeRate(address)` | **0x07b540e8** |
| `closeSwapsStEth(address,uint256[],uint256[],((…),(…)))` | 0x9606f781 |
| `transferToTreasury(address,uint256)` | 0x9dd267e6 |

## 3. M-309b (OBSERVED) — route matrix, with an identity differential as the positive control

`python3 findings/harness/router-route-test.py` — `eth_call` to the **proxy** `0x16d1…26fd`, bare
selector, block `0x197e910` (26,732,816), two identities: unprivileged `0x…dEaD` and the router owner
`0xD92E9F039E4189c342b4067Cc61f5d063960d248` (**simulation only — no transaction was sent**).

| selector | from `0x…dEaD` | from owner | reading |
|---|---|---|---|
| `0xe4340da9` emergStEth | `Error(IPOR_014)` | `Error(Address: low-level delegate call failed)` | routed; **router `_onlyOwner` is the gate**; owner passes it and the service is delegatecalled |
| `0x4928bf86` emergUsdt | `Error(IPOR_014)` | delegate-call failed | same |
| `0xb0639519` emergUsdc | `Error(IPOR_014)` | delegate-call failed | same |
| `0xfb4c5519` emergDai | `Error(IPOR_014)` | delegate-call failed | same |
| `0x07b540e8` getIpTokenExchangeRate | delegate-call failed | — | routed (view lens, no args ⇒ inner revert) |
| `0x9606f781` closeSwapsStEth | delegate-call failed | — | routed |
| `0x9dd267e6` transferToTreasury | delegate-call failed | — | routed (governance branch) |
| `0xdeadbeef` **control** | `Error(IPOR_012)` | `Error(IPOR_012)` | unrouted, both identities |
| `0xe4340da8` / `0xe4340000` / `0xa90d34e4` | `Error(IPOR_012)` | — | **exact 4-byte match required** |
| `0x9606f780` / `0x9dd267e5` | `Error(IPOR_012)` | — | near-misses of *known* selectors also fail ⇒ the method is sound |

**INFERRED:** the identity differential is what makes this a proof rather than a guess — the same
calldata changes its revert *class* when only `msg.sender` changes, so the branch is entered and its
only gate is the router's `_onlyOwner`. That is S85/M-305's "the service has no caller check, the router
is the only gate" measured end-to-end instead of read.

## 4. M-310 (OBSERVED, mechanism **RESOLVED**) — the five constants are stored as two's complements

The S85/M-304 anomaly survives a correct selector set: five dispatch keys are **not present as bytes** in
the executed code, while ~100 other dispatch keys are. It is not drift and not a dropped branch — **the
runtime holds the selector's negation**, because `sig == C.selector` is compiled as
`iszero(add(sig, -C))` and the constant is folded to `2^32 - C`.

```bash
curl -s -X POST https://ethereum-rpc.publicnode.com -H 'content-type: application/json' \
  -d '{"jsonrpc":"2.0","id":1,"method":"eth_getCode","params":["0xcc735caf5354415308dbd826e9734a70b69461d6","latest"]}' \
  | python3 -c 'import json,sys; open("/tmp/routercode.hex","w").write(json.load(sys.stdin)["result"][2:])'
for s in e4340da9 4928bf86 b0639519 fb4c5519 07b540e8 9606f781 9dd267e6; do printf '%s ' $s; grep -o -i "$s" /tmp/routercode.hex | wc -l; done
# e4340da9 0 | 4928bf86 0 | b0639519 0 | fb4c5519 0 | 07b540e8 0 | 9606f781 1 | 9dd267e6 1
python3 findings/harness/router-negated-constants.py
```

* 40,178 hex chars = 20,089 B; the five positive values have **0 hits** in either byte order. **But**
  `2^32 - C` is present for every one of them, and each negation is nameable from the bundle's own
  `evm.methodIdentifiers`:

| selector | stored constant | offset | name |
|---|---|---|---|
| `0xe4340da9` | `0x1bcbf257` | 0x1fce | `emergencyCloseSwapsStEth` |
| `0x4928bf86` | `0xb6d7407a` | 0x201f | `emergencyCloseSwapsUsdt` |
| `0xb0639519` | `0x4f9c6ae7` | 0x2070 | `emergencyCloseSwapsUsdc` |
| `0xfb4c5519` | `0x04b3aae7` | 0x20c1 | `emergencyCloseSwapsDai` |
| `0x07b540e8` | `0xf84abf18` | 0x25cd | `getIpTokenExchangeRate` |
| `0x2dbbdc5a` | `0xd24423a6` | 0x2267 | `IAmmOpenSwapLens.getAmmOpenSwapServicePoolConfiguration` |
| `0xac861561` | `0x5379ea9f` | 0x2d5a | `IAmmPoolsService.getAmmPoolServiceConfiguration` |

  Census of the runtime: **193** left-aligned `bytes4` `PUSH32` constants = **103** positive selectors +
  **7** negated selectors + **83** unresolved (error selectors `0x08c379a0`/`0x4e487b71`, `0xffffffff`,
  and calldata-building constants). Exactly seven, not five — my earlier scan only tested five.

### How it was pinned (the reduction that produced the answer)

1. A minimal 4-selector fallback compiled with the same settings keeps every constant **positive**
   (543 B) — so the negation is not unconditional.
2. A 100-selector chain, and the same chain behind one internal dispatcher called from both `fallback`
   and a batch loop (the abstract's shape), still keep them **positive** (10,919 B / 11,884 B). Chain
   length and the second call site are therefore not the cause.
3. **Swap one selector in the verified source** for a literal and diff the runtime:
   `IAmmCloseSwapServiceStEth.emergencyCloseSwapsStEth.selector` → `bytes4(0x11111111)` gives a build of
   **identical size** differing in exactly **4 bytes**, and the emitted constant is **`0xeeeeeeef`**.
   `0xeeeeeeef = 2^32 - 0x11111111`. The original's byte at that offset is `0x1bcbf257`, and
   `0x1bcbf257 = 2^32 - 0xe4340da9`. That arithmetic — not a codegen anomaly — is the whole mechanism.
4. Deleting the five branches shrinks the runtime by **741 B** (20,089 → 19,348), i.e. the branches are
   real code; they simply never carry the positive constant.

**OBSERVED ⇒ M-310 closed.** The earlier "absent from code" reading was an artefact of *my* scan
assumption (that a compared constant is stored as-is), not of the compiler or the deployment. This also
retro-explains the source-map hit I had dismissed in s58: `PUSH32 f84abf18…` was correctly attributed to
`getIpTokenExchangeRate.selector` — as its negation.

**New micro-surface (OBSERVED, inert):** two further negated dispatch keys were never route-tested —
`IAmmOpenSwapLens.getAmmOpenSwapServicePoolConfiguration` (`0x2dbbdc5a`) and
`IAmmPoolsService.getAmmPoolServiceConfiguration` (`0xac861561`). Both are configuration **getters**; the
next tick can route-test them in one call each if it wants the row filled, but neither is a value-moving
path.

## 4b. (superseded) the anomaly as first recorded


The S85/M-304 anomaly survives a correct selector set: these five dispatch keys are **not present as
bytes** in the executed code, while ~100 other dispatch keys are.

```bash
curl -s -X POST https://ethereum-rpc.publicnode.com -H 'content-type: application/json' \
  -d '{"jsonrpc":"2.0","id":1,"method":"eth_getCode","params":["0xcc735caf5354415308dbd826e9734a70b69461d6","latest"]}' \
  | python3 -c 'import json,sys; open("/tmp/routercode.hex","w").write(json.load(sys.stdin)["result"][2:])'
for s in e4340da9 4928bf86 b0639519 fb4c5519 07b540e8 9606f781 9dd267e6; do printf '%s ' $s; grep -o -i "$s" /tmp/routercode.hex | wc -l; done
# e4340da9 0 | 4928bf86 0 | b0639519 0 | fb4c5519 0 | 07b540e8 0 | 9606f781 1 | 9dd267e6 1
```

* 40,178 hex chars = 20,089 B; `e4340da9` **0 hits** in either byte order (`a90d34e4` also 0), and the
  same for the other four. `closeSwapsStEth`/`transferToTreasury` appear exactly once each.
* The constant inventory of the runtime is small and fully accounted for: **47 `PUSH4` immediates, 36
  distinct** = the router's own **35** ABI function selectors + `0xffffffff` (verified: every ABI
  selector is present, and `0xffffffff` is the only non-ABI one), and **105 distinct left-aligned
  `bytes4` `PUSH32` constants** (including `0x00000000`, `0x4e487b71` Panic, `0xffffffff`) = the
  dispatch keys plus error selectors.
* **Not drift:** the same five are absent from (a) Sourcify's `onchainBytecode`, (b) my recompile of the
  verified source, (c) the bundle's `creationBytecode`, and (d) the live code — and (b) is byte-identical
  to (d) apart from the metadata hash (§1).
* **Not a missing branch:** the *optimized IR* of that same compile **does** contain the comparison —
  `switch eq(_1, 0xe4340da900000000000000000000000000000000000000000000000000000000)` at IR offset
  184,104, with the matching `@src 5:16745:21138 "if (sig == IAmmCloseSwapServiceStEth.emergencyCloseSwapsStEth.selector) {…"`.
  ⇒ the comparison exists in the IR and is routed on chain, but its 4 bytes never reach the emitted code.

**RESOLVED (see §4):** these bullets were correct as measurements and wrong as an interpretation — the
values *are* in the runtime, as `2^32 - selector`. The "105 constants" line above is really **193**
left-aligned `bytes4` constants (103 positive selectors + 7 negated + 83 unresolved); the earlier 105
came from a looser harvest that dropped the negated ones. No `debug_traceCall` is needed.

## 5. Impact — unchanged, and why

**No payable candidate.** The emergency branch is reachable only by the owner (now measured, not
inferred), the price it uses is the oracle mark, and the only asymmetry it creates is the owner's
fee waiver (S85/M-306). An admin-privileged capability is out of scope for a bounty claim, so S28's
verdict stands. What this tick changes is the *evidence grade* of three earlier statements:

| statement | before | now |
|---|---|---|
| "the router source is the deployed code" | Sourcify `match`, unverified compile | **exact recompile match, 20,089 B, only the metadata hash differs** |
| "the emergency selectors are routed" | behavioural, with hand-computed selectors that were wrong | behavioural **with compiler-derived selectors** + owner-identity differential |
| "the gate is the router's `_onlyOwner`" | read from source | **measured**: revert class changes with `msg.sender` only |
| "five dispatch keys are missing from the code" (S85/M-304) | recorded as UNKNOWN | **REFUTED as a phenomenon**: they are present as `2^32 - selector` (M-310) |

## 6. Method notes (binding, appended to the S85 set)

26. A route test must use **selectors from the compiler's `evm.methodIdentifiers`**, never a hand-built
    signature: `CloseSwapRiskIndicatorsInput` is nested, and one wrong struct shape produced five
    convincing `IPOR_012` verdicts across two ticks.
27. The positive control for "routed" is an **identity differential**: the same calldata from the owner
    must change the revert class (here `IPOR_014` → delegate-call failure). Without it, `IPOR_014` alone
    cannot be told apart from a service-level revert.
28. Byte presence of a selector is **not** a routing oracle under solc 0.8.26/viaIR — but the reason is
    mundane: `sig == C` may be emitted as `iszero(add(sig, -C))`, so the runtime holds `2^32 - C`. Always
    search **both** `C` and `2^32 - C` before recording a dispatch key as absent (harness:
    `findings/harness/router-negated-constants.py`).
30. To attribute a constant, do a **delta compile**: swap the source expression for a distinctive literal
    and diff the runtime. A 4-byte diff whose new value is `2^32 - literal` identifies the arithmetic
    immediately — that is how M-310 was closed, after three negative reductions (minimal contract,
    100-case chain, batch call site) had ruled out the obvious causes.
29. Re-verify a struct type against the **bundle's own `stdJsonInput`** compile (not the repo, not a
    hand-written tuple) before hashing anything.

## 7. Run integrity

| run | calls | failures |
|---|---|---|
| `standing-watch.sh s59` (impl + wiring + pause + soap4 + emergency) | ~430 | 0 |
| `router-route-test.py` (13 selectors × 2 identities) | 18 | 0 |
| `eth_getCode` impl (publicnode) + proxy + impl-slot | 3 | 0 |
| Sourcify bundle fetch + solc 0.8.26 download + 3 compiles | 5 | 0 |
| `router-dispatch-mechanism.py` (PUSH4 census + selector scan) | 2 | 0 |
| `router-negated-constants.py` (constant census, negations resolved) | 1 | 0 |
| local solc builds: full source, optimized IR, minimal repro, 100-case repro, batch repro, branch-delete delta, selector-swap delta | 7 | 0 |

RPC notes: drpc returned **403 on `eth_getCode`** once this tick (the same failure S58 recorded) — the
3-endpoint retry in `router-route-test.py` (drpc → publicnode → mevblocker) covered it; `eth.mevblocker.io`
had a transient DNS failure. `pycryptodome` had to be reinstalled in this fresh sandbox for keccak.
Helper scripts left outside the repo for the compile experiment: `/tmp/cmp_router.py`, `/tmp/selcheck.py`,
`/tmp/sm2.py`, `/tmp/cand.py` (they depend on `/tmp` bundles; the in-repo harnesses are
`findings/harness/router-route-test.py` and `findings/harness/router-dispatch-mechanism.py`).
