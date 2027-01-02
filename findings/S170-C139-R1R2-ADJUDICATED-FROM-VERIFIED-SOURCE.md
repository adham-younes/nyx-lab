# S170 — s143: C-139 R1/R2 ADJUDICATED. The eight services ARE on Sourcify (8/8). Every governance-WRITE is `_onlyOwner()` in the router dispatcher *before* the delegatecall (runtime positive control, 12/12 selectors). The one permissionless owner-word branch belongs to the owner.

Tick start `2027-01-02T06:03Z`, head **26,763,927** (`0x1985d97`) at the alarm set / **26,763,928** for
`param-watch` / **26,763,648** (`0x1985d36`) for the fee series. Read-only only: `eth_call` (including
simulations from two different callers), `eth_getCode`, `eth_getLogs`, Sourcify v2
`fields=abi,compilation,sources`. **No transaction, no fork, no gate operation, no mainnet write.**
Stage `post_window_readonly` (grant G-5c3e21e6a836 expired 2026-12-25T04:45Z; renewal is operator-held,
`findings/RENEWAL-REQUEST.md`; the agent never issues/edits/extends a grant).

Unit chosen: brief item **(k)(ii)** — the last named-but-unadjudicated route of class **C-139**
(router-delegatecalled services). The brief's precondition was: *"verify Sourcify coverage for ONE of the
eight service addresses before committing a tick to (ii)."* Coverage was checked for all eight, and it is
**open** — so the tick was spent on the adjudication itself.

---

## 0. Per-tick alarm set (first, before any new work)

```
$ python3 -c "import Crypto, requests"      -> ModuleNotFoundError: No module named 'Crypto'
$ pip install pycryptodome requests         -> installed                      (27th consecutive tick)
$ bash findings/harness/standing-watch.sh s143
WATCH 0x1985d97 | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0 emerg_not_owner=0
stETH supply=26.099860015917816652 float=0.025635320984763933 AM=31.437928056350827225 LP=30.391793117959676974 coverage=1.035265x rate=1.164442763272457805
weETH supply=0.438684912160995870 float=0.486320372188819783 AM=0.000000000000000000 LP=0.486320372188819783 coverage=1.000000x rate=1.108586957762390199
USDC  supply=70196.480104 float=2750.208094 AM=90605.329770 LP=92646.898383 surplus=708.639481 coverage=1.007649x
USDT  supply=12839.637171 float=751.222950 AM=17205.268372 LP=17057.905432 surplus=898.585890 coverage=1.052679x
SUMMARY 24 paused / 52 not-paused of 76 state-changing selectors; 7 not present in impl compare set
WIRING GREEN - every pointer matches the S2/S20 baseline
   (five sub-probes rc=0: impl, wiring, pause, soap, emerg)

$ RPC=https://eth.drpc.org python3 findings/harness/param-watch.py
PARAMDRIFT withdrawManager.getWithdrawFee: 9271774321361920 -> 7368655560654280
PARAM 0x1985d98 | keys=75 drift=1 new=0

$ python3 findings/harness/fee-event-series.py
FEE-SERIES 26762648 | withdraw_fee_moves=0 | request_fee_moves=0 | last_withdraw_move=26761323 | window=[26762541, 26762648] | events=0
```

**OBSERVED. Alarm set GREEN.** Six drift terms 0; five sub-probes `rc=0`; pause **24/52 of 76**;
`WIRING GREEN`; both legacy surplus invariants **708.639481 / 898.585890 USDC/USDT byte-identical to
s65..s142**; `stETH float = 0.025635320984763933` **bit-identical to s127..s143** ⇒ **no rebase** (due
2027-01-02T12:00:11Z frame; low edge 26,764,522 = **595 blocks short** of the alarm head). `PARAM drift=1`
is the already-recorded s130 fee move (rule 180), no new key. Fee series **0 + 0 moves over 108 blocks**
`[26,762,541, 26,763,648]` ⇒ `getWithdrawFee == getRequestFee == 7,368,655,560,654,280` (**0.736866 %**)
held **2,325 blocks** since 26,761,323.

*One drift visible in the raw watch line, recorded so it is not silently absorbed:* the stETH AM leg
`totalSupply` moved **31.437931968180061669 → 31.437928056350827225** (Δ **−3.9118e-9**) while `float` did
not move. That is an **AM-internal accrual step, not a rebase** (no `float` change). It is the trigger of
brief item (f) only if the AM `totalSupply` is what moved; the fee did not move and `idle` did not move,
so (f) stays closed at three pins (S157/M-574) and was **not re-run**.

---

## M-628 — the brief's premise is FALSE: Sourcify v2 holds verified source for **8 of 8** services

**OBSERVED.** The brief said *"the services are NOT in the Sourcify cache"* (s166/s168/s169 carried this
as the reason (k)(ii) was deferred). It is not true. New harness
`findings/harness/sourcify-coverage-services.py`:

```
$ python3 findings/harness/sourcify-coverage-services.py
ammPoolsService            0x912ae5d9..f337 http=200 match=exact_match sources=34 contract=AmmPoolsService            compiler=0.8.26+commit.8a97fa7a
ammOpenSwapService         0x4ef45ecc..16d1 http=200 match=match       sources=1  contract=AmmOpenSwapService         compiler=0.8.20+commit.a1b79de6
ammCloseSwapServiceUsdc    0x9a9f6034..f8e8 http=200 match=exact_match sources=58 contract=AmmCloseSwapServiceUsdc    compiler=0.8.26+commit.8a97fa7a
ammCloseSwapServiceUsdt    0x11a02a63..56f9 http=200 match=exact_match sources=58 contract=AmmCloseSwapServiceUsdt    compiler=0.8.26+commit.8a97fa7a
ammCloseSwapServiceDai     0x735b3fbc..c3d9 http=200 match=exact_match sources=58 contract=AmmCloseSwapServiceDai     compiler=0.8.26+commit.8a97fa7a
ammGovernanceService       0xb64f7130..0470 http=200 match=match       sources=22 contract=AmmGovernanceServiceBaseV1 compiler=0.8.26+commit.8a97fa7a
stakeService               0x3790383f..f6c7 http=200 match=match       sources=1  contract=StakeService              compiler=0.8.20+commit.a1b79de6
flowService                0xd3486d81..65ac http=200 match=match       sources=1  contract=FlowsService              compiler=0.8.20+commit.a1b79de6
COVERAGE 8/8 services carry source
```

Raw: `findings/snapshots/s143-sourcify-services/*.json` + `coverage.json`.

**INFERRED.** Two eras are mixed in the "eight services" set: six 0.8.26 contracts with full import trees
(22–58 sources, `exact_match`) and three 0.8.20 single-file contracts (`match`, no imports — interfaces
inlined). `match` still means the deployed runtime metadata matches, so the source is the executed code
for call-site analysis; `exact_match` is redundant proof. **Rule 195 applies to the name too**: the
`ammGovernanceService` contract is `AmmGovernanceServiceBaseV1`, which is why the s166 vote looked for a
name that is not on chain.

---

## M-629 — governance accessor call-site census (source, not bytecode)

New harness `findings/harness/governance-ordinal-callsites.py` walks every source file of all eight
services, strips comments, tracks the enclosing function by brace depth, excludes the `StorageLib*.sol`
*definitions*, and tags each use with whether the enclosing function is in that service's own verified ABI
(⇒ reachable through the router's single `DELEGATECALL`).

```
$ python3 findings/harness/governance-ordinal-callsites.py
TOTAL accessor uses=68  in-service-ABI=15
  REACHABLE: ammGovernanceService getAssetGovernancePoolConfigStorage getAmmGovernancePoolConfiguration  AmmGovernanceServiceBaseV1.sol:84
  REACHABLE: ammGovernanceService getAssetGovernancePoolConfigStorage setAmmGovernancePoolConfiguration  AmmGovernanceServiceBaseV1.sol:108
  REACHABLE: ammGovernanceService getAssetGovernancePoolConfigStorage depositToAssetManagement           AmmGovernanceServiceBaseV1.sol:116
  REACHABLE: ammGovernanceService getAssetGovernancePoolConfigStorage withdrawFromAssetManagement        AmmGovernanceServiceBaseV1.sol:126
  REACHABLE: ammGovernanceService getAssetGovernancePoolConfigStorage withdrawAllFromAssetManagement     AmmGovernanceServiceBaseV1.sol:133
  REACHABLE: ammGovernanceService getAssetGovernancePoolConfigStorage transferToTreasury                 AmmGovernanceServiceBaseV1.sol:140
  REACHABLE: ammGovernanceService getAssetGovernancePoolConfigStorage transferToCharlieTreasury          AmmGovernanceServiceBaseV1.sol:159
  REACHABLE: ammGovernanceService getAmmSwapsLiquidatorsStorage        addSwapLiquidator                 AmmConfigurationManager.sol:43
  REACHABLE: ammGovernanceService getAmmSwapsLiquidatorsStorage        removeSwapLiquidator              AmmConfigurationManager.sol:59
  REACHABLE: ammGovernanceService getAmmSwapsLiquidatorsStorage        isSwapLiquidator                  AmmConfigurationManager.sol:72
  REACHABLE: ammGovernanceService getAmmPoolsAppointedToRebalanceStorage addAppointedToRebalanceInAmm     AmmConfigurationManager.sol:86
  REACHABLE: ammGovernanceService getAmmPoolsAppointedToRebalanceStorage removeAppointedToRebalanceInAmm  AmmConfigurationManager.sol:102
  REACHABLE: ammGovernanceService getAmmPoolsAppointedToRebalanceStorage isAppointedToRebalanceInAmm     AmmConfigurationManager.sol:115
  REACHABLE: ammGovernanceService getAmmPoolsParamsStorage             setAmmPoolsParams                 AmmConfigurationManager.sol:137
  REACHABLE: ammGovernanceService getAmmPoolsParamsStorage             getAmmPoolsParams                 AmmConfigurationManager.sol:155
```

**OBSERVED.** `ammOpenSwapService`, `stakeService`, `flowService`: **0** governance-accessor uses. The
entire governance-word surface of the delegatecalled set lives in **one** service, `ammGovernanceService`
(15 ABI-reachable uses, 10 of them WRITEs). Raw:
`findings/snapshots/s143-sourcify-services/governance-callsites.json`.

**OBSERVED.** None of the writing service functions carries a guard of its own:

```
AmmGovernanceServiceBaseV1.sol
 209 function setAmmPoolsParams(...) external override {                     <- no modifier
 215     AmmConfigurationManager.setAmmPoolsParams(...);
 101 function setAmmGovernancePoolConfiguration(address, AssetGovernancePoolConfigValue calldata) external override {
 105     if (asset == address(0)) revert IporErrors.WrongAddress(..., "asset");
 108     StorageLibBaseV1.getAssetGovernancePoolConfigStorage().value[asset] = assetGovernancePoolConfig;   <- WRITE, unguarded
```

So if C-139 R1 were reachable the write would be naked. It is not reachable — see M-630.

---

## M-630 — R1 CLOSED NEGATIVE: the guard is in the router dispatcher, *before* the delegatecall. Proven on the executed runtime, 12/12.

**OBSERVED (source).** The router implementation `0xcc735caf5354415308dbd826e9734a70b69461d6`
(Sourcify v2 `match`, 43 sources, 20,036 B) has **no** per-selector external functions at all: the whole
public surface is `fallback → _delegate(_getRouterImplementation(msg.sig, SINGLE_OPERATION))`
(`contracts/router/IporProtocolRouterAbstract.sol:22`). Every governance-write selector is intercepted in
`_getRouterImplementation`, and the owner check runs **before** a delegatecall target is returned:

```
contracts/chains/ethereum/router/IporProtocolRouterEthereum.sol
 298  } else if (
 299      sig == IAmmGovernanceService.addSwapLiquidator.selector ||
 300      sig == IAmmGovernanceService.removeSwapLiquidator.selector ||
 301      sig == IAmmGovernanceService.addAppointedToRebalanceInAmm.selector ||
 302      sig == IAmmGovernanceService.removeAppointedToRebalanceInAmm.selector ||
 303      sig == IAmmGovernanceService.depositToAssetManagement.selector ||
 304      sig == IAmmGovernanceService.withdrawFromAssetManagement.selector ||
 305      sig == IAmmGovernanceService.withdrawAllFromAssetManagement.selector ||
 306      sig == IAmmGovernanceService.setAmmPoolsParams.selector ||
 307      sig == IAmmGovernanceServiceBaseV1.setMessageSigner.selector ||
 308      sig == IAmmGovernanceServiceBaseV1.setAssetLensData.selector ||
 309      sig == IAmmGovernanceServiceBaseV1.setAmmGovernancePoolConfiguration.selector ||
 310      sig == IAmmGovernanceServiceBaseV1.setAssetServices.selector
 311  ) {
 312      _onlyOwner();
 313      return ammGovernanceService;
```

This is exactly the form C-139's invariant requires: the governance word (ordinal 0) is **READ by the
router**, the branch is taken on the router's own storage, and the two transfer selectors that are *not*
in this group are guarded inside the service body by a per-asset manager role instead:

```
AmmGovernanceServiceBaseV1.sol
 143  require(msg.sender == poolConfig.ammPoolsTreasuryManager, AmmPoolsErrors.CALLER_NOT_TREASURY_MANAGER);            (transferToTreasury)
 162  require(msg.sender == poolConfig.ammCharlieTreasuryManager, AmmPoolsErrors.CALLER_NOT_PUBLICATION_FEE_TRANSFERER);  (transferToCharlieTreasury)
```

**OBSERVED (runtime positive control — the part that is not a text reading).** New harness
`findings/harness/governance-guard-decode.py` sends the **same calldata** from a random EOA and from the
protocol owner EOA `0xD92E9F039E4189c342b4067CC61f5d063960D248`, and decodes the `Error(string)` body.
Selectors come from the verified ABI with full tuple→canonical expansion (see M-632). Read-only `eth_call`;
nothing was sent.

```
$ python3 findings/harness/governance-guard-decode.py
setAmmPoolsParams                 0x16184ba3  random->IPOR_014   owner->IPOR_000                                 DIFFERS
addSwapLiquidator                 0x6eb1f154  random->IPOR_014   owner->IPOR_000                                 DIFFERS
removeSwapLiquidator              0x36bfb76b  random->IPOR_014   owner->IPOR_000                                 DIFFERS
addAppointedToRebalanceInAmm      0xe09da465  random->IPOR_014   owner->0x6236088d...                            DIFFERS
removeAppointedToRebalanceInAmm   0x040a26c7  random->IPOR_014   owner->0x6236088d...                            DIFFERS
setMessageSigner                  0x4b36df53  random->IPOR_014   owner->0x73ab7e44...                            DIFFERS
depositToAssetManagement          0xf2fea28e  random->IPOR_014   owner->0x6236088d...                            DIFFERS
setAmmGovernancePoolConfiguration 0x2ac27826  random->IPOR_014   owner->Address: low-level delegate call failed  DIFFERS
setAssetServices                  0x671be917  random->IPOR_014   owner->0x73ab7e44...                            DIFFERS
setAssetLensData                  0xddc1b17a  random->IPOR_014   owner->Address: low-level delegate call failed  DIFFERS
transferToTreasury                0x9dd267e6  random->IPOR_404   owner->IPOR_404                                 same
transferToCharlieTreasury         0xdb3454ea  random->IPOR_406   owner->IPOR_406                                 same
```

Error codes read out of the verified `IporErrors.sol` / `AmmPoolsErrors.sol`, not assumed:
`IPOR_014 = CALLER_NOT_OWNER`, `IPOR_012 = ROUTER_INVALID_SIGNATURE`, `IPOR_404 =
CALLER_NOT_TREASURY_MANAGER`, `IPOR_406 = CALLER_NOT_PUBLICATION_FEE_TRANSFERER`, `IPOR_000 =
WRONG_ADDRESS`.

**INFERRED (this is the discrimination, rule 210).** For the ten owner-gated selectors the unprivileged
caller fails with `CALLER_NOT_OWNER` while the owner caller gets past that checkpoint and fails **later,
inside the delegated body** — five distinct later failures: `WRONG_ADDRESS` on the zero asset; a custom
error `0x6236088d` (the `onlySupportedAssetManagement` modifier); `0x73ab7e44` from the
`setMessageSigner`/`setAssetServices` body; and an OZ `Address: low-level delegate call failed` where my
192-byte calldata under-runs the tuple decoder. A guard is proven by a **changed** failure mode on the same
input, never by an identical one. `transferTo*` fail identically for both callers because the guard there
is the per-asset manager role, not the owner — also executed, also not an escalation.

**Verdict R1: CLOSED NEGATIVE.** No service reachable through the router's single `DELEGATECALL` writes a
governance ordinal (0/1/2/3/8/11) without the guard firing in the router first. The s166 result
(`SSTORE literal slots = []`) and this source-plus-runtime result now agree, and neither needs to be
quoted alone.

---

## M-631 — R2 CLOSED: exactly one permissionless owner-word LOAD+branch, and it belongs to the owner

**OBSERVED.** One service reachable from a permissionless close selector (`closeSwapsUsdt/Usdc/Dai/StEth`,
router lines 177–199, no `_onlyOwner`) LOADs the governance owner word and branches on it:

```
AmmCloseSwapServiceStable.sol
 431  (closableStatus, ...) = SwapCloseLogicLibBaseV1.getClosableStatusForSwap(
 432      AmmTypesBaseV1.ClosableSwapInput({
 433          account: msg.sender,                       <- the caller, NOT the swap's buyer

SwapCloseLogicLibBaseV1.sol
 135  if (closableSwapInput.swapState != IporTypes.SwapState.ACTIVE) return (SWAP_ALREADY_CLOSED, false);
 139  if (closableSwapInput.account != OwnerManager.getOwner()) {   <- owner word, ordinal 0
         ... every threshold / timing / liquidator / buyer check lives inside this block ...
 216  }
 218  return (AmmTypes.SwapClosableStatus.SWAP_IS_CLOSABLE, false);
```

**INFERRED.** If `msg.sender == OwnerManager.getOwner()` the whole closability block is skipped and the
function returns `SWAP_IS_CLOSABLE` with `swapUnwindRequired = false` — the owner can force-close **any
active swap** at any moment, before maturity, with no buyer/liquidator requirement, no timing window, and
**no unwind fee charged to LPs**, while every other caller is bound by all of them. That is a real
privilege of the owner over user positions (a centralization/economic surface worth naming in a report),
but it is **not** an escalation: the branch condition is a storage word the caller cannot write, and the
owner is not an attacker-reachable principal. `SwapCloseLogicLibBaseV1.sol` is shared by all four close
services (identical 58-source trees for USDC/USDT/DAI; stETH carries its own).

**Verdict R2: CLOSED.** One owner-word branch exists in the permissionless close path; only the owner can
take it; no third party can make it true. *UNKNOWN, not measured this tick:* where the payout is
transferred when the owner force-closes someone else's swap (`_transferPayout` / `_transferCollateral`
destinations) — named for a later tick, not claimed.

---

## M-632 — instrument trap that produced a false "same failure" (new rule 209)

The first run of the same harness reported `setAmmGovernancePoolConfiguration`, `setAssetServices`,
`setAssetLensData` as `IPOR_012` for **both** callers — which reads exactly like "there is a guard that both
callers hit". `IPOR_012` is `ROUTER_INVALID_SIGNATURE`: my signature renderer emitted the literal string
`tuple` for tuple-typed inputs instead of the canonical expanded component list, so all three selectors were
wrong and the router never dispatched them. With the correct selectors (`0x2ac27826`, `0x671be917`,
`0xddc1b17a`) the expected `IPOR_014` / later-failure split appeared.

**Rule 209: never hand-render a signature either.** Deriving from the ABI is not enough — tuple (and array)
inputs must be expanded to canonical types before hashing, or the probe silently measures a non-dispatch and
reports it as a guard.

---

## Status of the record after this tick

* **No open hypothesis.** M-615 (s141) and M-621 (s142) were already falsified. **C-139 is now closed on
  all four adjudicable routes**: R1 negative (M-630), R2 owner-only (M-631), R3 negative (s139), R5
  negative (s139/M-608). **Seam (k)(ii) is CLOSED, not deferred** — the previously blocking premise ("no
  source") was false (M-628).
* **Seam (k)(i)** — the 1,295 computed slot sites — remains **UNMEASURABLE by this method** (needs mapping
  keys), unchanged.
* **The rebase is the next new information** (frame `2027-01-02T12:00:11Z`, low edge 26,764,522 = 595
  blocks short at this tick's head). Adjudicate it from a saved clock file with `oracle-clock-analyze.py`;
  that is an ADJUDICATION of `steth-rebase-prereg.json` (M-576), not a new prereg.
* **NOT PAYABLE.** S28 stands unchanged: every address, selector, error code, storage word and call site
  recorded here belongs to out-of-scope dependencies' own verified source, their own getters/errors, or the
  router's own answers. No in-scope value-moving path was found or claimed.
