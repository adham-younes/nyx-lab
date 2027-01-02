# S167 — the nine role-gated WithdrawManager selectors resolved: three lenses agree, and the authority graph names who can move each parameter

Tick **s140**, `2027-01-02T05:0xZ`. Head **26,762,344** (`0x1985c68`) at the tick start, **26,762,346**
(`0x1985c6a`) at the alarm set, **26,762,347** (`0x1985c6b`) for `param-watch` / `fee-event-series`,
**26,762,356** and **26,762,360** for the two resolve runs.
Read-only: `eth_getCode`, `eth_call`, `eth_getBlockByNumber`, `eth_getLogs` (fee series only), Sourcify v2 ABI read.
**No transaction, no fork, no mainnet write.**
Stage `post_window_readonly` (grant G-5c3e21e6a836 expired 2026-12-25T04:45Z; renewal operator-held,
`findings/RENEWAL-REQUEST.md`; the agent never issues/edits/extends a grant).

This tick closes the one open datum the s139 authority probe carried into the brief (item (c)): *of the 28
`PUSH4` constants in the stETH AM `WithdrawManager` (`0xad88f4…ee79`), 9 answer a non-zero role through
`getTargetFunctionRole`; which function does each role gate?* The instrument is
`findings/harness/manager-role-selector-resolve.py` (new), which cross-checks three lenses instead of
trusting any one of them: the **bytecode** (instruction-walk `PUSH4` census), the **verified source**
(Sourcify v2 ABI), and the **gate's own on-chain answer** (`getTargetFunctionRole`, `getRoleGrantDelay`,
`getRoleAdmin`, `hasRole`, `canCall` from the AccessManager itself).

---

## M-612 — alarm set GREEN; the rebase has still not fired; the fee has held 1,024 blocks

**OBSERVED** — `bash findings/harness/standing-watch.sh s140` (5 sub-probes, `rc=0` each):

```
WATCH 0x1985c6a | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0 emerg_not_owner=0
stETH supply=26.099860015917816652 float=0.025635320984763933 AM=31.437938966406673748 LP=30.391804028015523496 coverage=1.035265x rate=1.164443181284502309
weETH supply=0.438684912160995870 float=0.486320372188819783 AM=0.000000000000000000 LP=0.486320372188819783 coverage=1.000000x
USDC  supply=70196.480104 float=2750.208094 AM=90605.020049 LP=92646.588662 surplus=708.639481 coverage=1.007649x
USDT  supply=12839.637171 float=751.222950 AM=17205.288344 LP=17057.925404 surplus=898.585890 coverage=1.052678x
# SUMMARY 24 paused / 52 not-paused of 76 state-changing selectors; 7 not present in impl compare set
WIRING GREEN - every pointer matches the S2/S20 baseline
```

Both legacy `surplus` invariants are **byte-identical to s65..s139** (`708.639481` / `898.585890`), pause
census **24/52 of 76** unchanged.

**OBSERVED** — `RPC=https://eth.drpc.org python3 findings/harness/param-watch.py` →
`PARAM 0x1985c6b | keys=75 drift=1 new=0`; the single drift line is
`withdrawManager.getWithdrawFee: 9271774321361920 -> 7368655560654280`, i.e. the **already-recorded s130
move** compared against an un-sealed baseline (rule 180), not a new move.

**OBSERVED** — `python3 findings/harness/fee-event-series.py` →
`FEE-SERIES 26762347 | withdraw_fee_moves=0 | request_fee_moves=0 | last_withdraw_move=26761323 |
window=[26762243, 26762347] | events=0 | RAW_LOGS 0 events`. Fee **0.736866 %** (`7,368,655,560,654,280`)
set at **26,761,323** has therefore held **1,024 blocks**.

**OBSERVED** — the stETH `float` is **`0.025635320984763933`**, bit-identical to s129..s139 ⇒ **no rebase
since 26,757,377**. The pre-registered window (`steth-rebase-prereg.json`, CONFIRMED, M-576) is
`2027-01-02T12:00:11Z` frame / `12:21:35Z..12:23:11Z` time window / `~[26,764,522, 26,764,551]` block
(±45, estimator = span block-time **12.05798 s/block**). At pin 26,762,360 the head is **2,162 blocks
short** of the low edge, so **adjudication is not due** and no new prereg was written (rules 98/191).

---

## M-613 — L1 structure: the instruction walk gives 28 distinct `PUSH4`, and the naive byte scan over-counts by 7

**OBSERVED** — `RPC=https://eth.drpc.org python3 findings/harness/manager-role-selector-resolve.py`:

```
# manager 0xad88f84c152f9a65f71472235f9e8f3f63abee79 runtime len=8872 B
# L1 PUSH4 sites (instruction walk) = 53 over 28 distinct constants; naive byte scan = 35 distinct;
   only-in-naive = ['21eed1cd','4300081a','4f6602a1','578063dc','6a761461','76dadd6b','dd786bf9']
# L2 Sourcify match=match runtimeMatch=match verifiedAt=2026-11-17T02:20:17Z functions=21
# L1xL2 dispatch alignment: 21 of 21 ABI selectors found as PUSH4; 0 ABI selectors absent from the PUSH4 set
```

So the **28** figure carried from s139 is confirmed by the instruction walk, and the byte scan that would
have been the cheap route is **wrong by 7 constants** — exactly the failure mode rule 203 names (a `0x63`
byte inside a wider push immediate is not a `PUSH4`; `578063dc` is visibly the tail of `PUSH1 0x80;
PUSH1 0x40; MSTORE`). **Structural calibration (rule 202):** all **21** ABI function selectors are present
as real `PUSH4` operands, and no ABI selector is missing from the census.

## M-614 — L2×L3: the nine gated selectors resolve, one signature each, and the role multiset matches s139 exactly

**OBSERVED** — pins 26,762,356 and 26,762,360, `getTargetFunctionRole(0xad88f4…ee79, sel)` asked of the
AccessManager `0xa328…7238` for every distinct `PUSH4`:

| selector | role | grantDelay | role admin | pc(s) | signature (Sourcify v2 ABI) |
|---|---|---|---|---|---|
| `0x103cd6c8` | **901** | 0 | 100 | 297, 308 | `updateRequestFee(uint256)` |
| `0x2eb6be66` | **100** | 0 | 1 | 212, 271 | `updatePlasmaVaultAddress(address)` |
| `0x5aa42e1c` | **3** | 0 | 0 | 282 | `canWithdrawFromRequest(address,uint256)` |
| `0x87ef0b87` | **5** | 0 | 5 | 256 | `setupContext(address)` |
| `0x99fd908c` | **100** | 0 | 1 | 138, 149 | `updateWithdrawWindow(uint256)` |
| `0xd8b3b0b4` | **3** | 0 | 0 | 42, 101 | `canWithdrawFromUnallocated(uint256)` |
| `0xdaf635de` | **902** | 0 | 100 | 112 | `updateWithdrawFee(uint256)` |
| `0xdb99bddd` | **5** | 0 | 5 | 123 | `clearContext()` |
| `0xdf7843ae` | **200** | 0 | 100 | 75 | `releaseFunds(uint256,uint256)` |

The role multiset is **{3,3,5,5,100,100,200,901,902}** — **identical** to the multiset s139 obtained
without the signature map, so the two ticks agree on the gate and this tick supplies the names. The other
**12 ABI functions are ungated** (`role=0`): the six getters, `authority()`, `setAuthority(address)`,
`isConsumingScheduledOp()`, `proxyInitialize(address)`, `requestShares(uint256)`, `requestInfo(address)`.
The remaining **7 `PUSH4` constants are not ABI selectors** — six are outbound selectors of the tokens the
manager calls (`70a08231` = `balanceOf(address)` at pc 3153, plus `38d52e0f`, `94c7d7ee`, `965c501e`,
`9dc2bceb`, `c6e6f592`) and `ffffffff` appears 19 times as the `uint32` mask `(x >> 160) & 0xffffffff`
shape — no ABI function is hidden behind them.

**INFERRED** — every gated entry point has **`grantDelay = 0`**: there is no AccessManager execution delay
between a grant and its effect for any of the six gated roles. This is the measured reason the fee moves in
the same block as the setter transaction observed in S153.

## M-615 — L3 role holders: the vault holds role 3, the single EOA holds 200/901/902, and roles 5 and 100 have no member in the probed set

**OBSERVED** — `hasRole(role, account)` from the AccessManager (candidate set includes the manager's own
`getPlasmaVaultAddress()` answer, which is **`0xb8a451107a9f87fde481d4d686247d6e43ed715e`** — the stETH
AM vault, resolved on-chain, not from memory):

| role | gates | holder(s) in the probed set |
|---|---|---|
| **3** | `canWithdrawFromRequest`, `canWithdrawFromUnallocated` | **stETH AM vault `0xB8a4…715E`** (`hasRole` word0 = `0x…01`, remaining words 0) |
| **5** | `setupContext`, `clearContext` | **none** of {operator EOA, proxy owner, poolsTreasuryManager, vault, stETH AmmTreasury, manager self, AccessManager self, control} |
| **100** | `updatePlasmaVaultAddress`, `updateWithdrawWindow` | **none** of the same set |
| **200** | `releaseFunds` | operator EOA `0x6d3b…e6e6` |
| **901** | `updateRequestFee` | operator EOA `0x6d3b…e6e6` |
| **902** | `updateWithdrawFee` | operator EOA `0x6d3b…e6e6` |

`canCall(caller, 0xad88f4…ee79, selector)` — the gate's own verdict — is **TRUE for the operator on
exactly 200/901/902** and **false on the other six**, and **false for the control address on all nine**
(the negative control that makes the column evidence, rule 102).

**OBSERVED — the admin chains:**

```
role    3 chain [3, 0]        holders {stETH AM vault: [3]}
role    5 chain [5]           holders NONE of the probed set
role  100 chain [100, 1]      holders NONE of the probed set
role  200 chain [200, 100, 1] holders {operator EOA: [200]}
role  901 chain [901, 100, 1] holders {operator EOA: [901]}
role  902 chain [902, 100, 1] holders {operator EOA: [902]}
```

`getRoleGuardian(3) = 2`. Role **5 is self-administered** (admin = 5), so its only route to existence is a
holder of role 5 granting role 5 — and there is no holder; roles 200/901/902 are administered by **100**,
which is administered by **1**, and **neither 100 nor 1 has a member in the probed set**.

**INFERRED** — the authority graph of the stETH AM `WithdrawManager` is a **two-tier split**: the vault
itself is the only caller of the request-withdrawal *checks* (role 3), while **one EOA moves every
parameter that is callable today** (withdraw fee, request fee, funds release). Nobody in the probed set can
grant or revoke any of those three roles (`admin=100`, `admin(100)=1`), so the EOA's authority is not
revocable by the addresses the engagement already knows about. That is a **centralisation fact about an
out-of-scope dependency**, not a vulnerability: role-gated privileged parameters are admin risk by
definition (the same class as the S153/M-559 finding).

**HYPOTHESIS (not claimed)** — `setupContext(address)` / `clearContext()` (role 5) being holder-less would
make the manager's context path dead code; if `canWithdrawFromRequest` depends on a context set only by
`setupContext`, the whole request-withdrawal path would be inert despite the vault holding role 3. This is
**not measured**: it needs the body of `canWithdrawFromRequest` at call-site level, which is exactly the
source-call-site instrument that brief item (k)(ii) already names for the eight services.

## M-616 — verdict

**OBSERVED** — the open datum is closed: 9 of 28 `PUSH4` constants are role-gated, each maps to exactly one
ABI signature, and each role's holder set is measured. **NOT PAYABLE; S28 stands** — every number read is
the runtime bytecode of the out-of-scope `WithdrawManager`, its verified source, its own getters, or the
AccessManager's own answers. Nothing here is reachable by an unprivileged actor: the two selectors a
third party can *call* (`canWithdrawFromRequest`, `canWithdrawFromUnallocated`) are `require`-shaped
checks gated to the vault, and the three the EOA can call move parameters within the caps already measured
(fee ≤ 50 %, S152/M-540).

**NOT measured this tick** (recorded, never flat): the rebase (2,162 blocks short), the fee-edge re-pin
(trigger did not fire), per-selector delegatecall reachability, C-139 R1/R2, the 1,295 computed-slot sites,
source call-site analysis of the eight services, the `canWithdrawFromRequest` body.

---

## Reproduction

```bash
cd /workspace/project/nyx-lab
python3 -c "import Crypto, requests" || pip install --quiet pycryptodome requests
bash findings/harness/standing-watch.sh s140
RPC=https://eth.drpc.org python3 findings/harness/param-watch.py
python3 findings/harness/fee-event-series.py
RPC=https://eth.drpc.org python3 findings/harness/manager-role-selector-resolve.py
# artifact: findings/snapshots/s140-role-selectors/role-selectors.json
```
