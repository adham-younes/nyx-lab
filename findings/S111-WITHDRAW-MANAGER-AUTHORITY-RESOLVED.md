# S111 — tick s84: the WithdrawManager fee authority is an OZ AccessManager role held by one EOA (M-395 resolved)

Read-only tick. No transaction, no fork, no gate op. Stage `post_window_readonly` (grant
`G-5c3e21e6a836` expired 2026-12-25T04:45Z; renewal is operator-held — `findings/RENEWAL-REQUEST.md`).
RPC `https://eth.drpc.org`. pycryptodome installed first (21st tick).

Pins: structure `26,740,705` (`0x19807e1`), parameters `26,740,706` (`0x19807e2`), fee
`26,740,705–26,740,707`, authority probe `26,740,715` and `26,740,723`.

---

## 1. Per-tick baseline — OBSERVED (all green)

```
$ env -u RPC -u NYX_RPC bash findings/harness/standing-watch.sh s84
WATCH 0x19807e1 | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0 emerg_not_owner=0
# SUMMARY 24 paused / 52 not-paused of 76 state-changing selectors; 7 not present in impl compare set
WIRING GREEN - every pointer matches the S2/S20 baseline
stETH supply=26.099860015917816652 AM=31.413661728768018403 LP=30.367521495656558517 coverage=1.035293x rate=1.163512811070096733
weETH supply=0.438684912160995870 AM=0.000000000000000000 LP=0.486320372188819783 coverage=1.000000x rate=1.108586957762390199
USDC  supply=70196.480104 AM=90582.157116 LP=92623.725729 surplus=708.639481 coverage=1.007651x
USDT  supply=12839.637171 AM=17203.323730 LP=17055.960790 surplus=898.585890 coverage=1.052685x

$ RPC=https://eth.drpc.org python3 findings/harness/param-watch.py
PARAM 0x19807e2 | keys=75 drift=0 new=0

$ RPC=https://eth.drpc.org python3 findings/harness/fee-update-watch.py
pin 26,740,705  fee 10,831,954,427,582,520 (1.083195 %)  idle 2,251,443,348,425,784,830
                maxWithdraw 31,413,661,570,469,149,999  bound 2,276,097,937,558,129,049   -> no re-bisect

$ RPC=https://eth.drpc.org python3 findings/harness/fee-edge-threshold.py
# block 26,740,707  idle 2,251,443,348,425,784,830  mw 31,413,661,585,325,811,596
f* = 928,329,165,248,361,364 wad = 92.832917 %   live fee 1.083195 %   distance 91.749721 pp
VERDICT: liquidity (idle) is the binding instant-withdraw constraint at the live fee.
```

Coverage is byte-identical to s65–s83; the fee plateau since block 26,739,885 continues; the
fee-edge alarm is not tripped (fee 91.75 pp below f*).

---

## 2. M-398 (OBSERVED) — M-395 resolved: the fee authority is AccessManager role 902 on one EOA

S109/M-395 recorded the authority as UNKNOWN because `0xad88f84c…` reverts on
`owner()/getOwner()/admin()/getAdmin()/governance()`. That only proved those selectors are
**absent**, not that the authority is unreadable. The revert data names the real mechanism:

```
eth_call updateWithdrawFee(uint256) from 0x…DeaDBeef
  -> 0x068ca9d8 0000000000000000000000000000000000000000000000000000000000000000
4byte.directory id 1112053: 0x068ca9d8 = AccessManagedUnauthorized(address)
```

`AccessManaged` is OpenZeppelin v5: the caller check delegates to a separate `AccessManager`
contract held in an immutable. Read from state:

| item | value | how |
|---|---|---|
| code size of `0xad88f84c…` | 8,872 B | `eth_getCode` |
| EIP-1967 impl/admin/beacon | all zero | `eth_getStorageAt` x3 — **not a proxy** |
| storage slots 0..47 | **all zero** | `eth_getStorageAt` x48 — authority is an immutable |
| `authority()` | `0xa3281cd6a4b7e4d324ba06be334861e867fa7238` (18,539 B) | `eth_call` |

### Role-gated surface of the WithdrawManager (28 PUSH4 constants -> AccessManager)

| selector | signature (4byte id) | role | grant delay | admin role |
|---|---|---|---|---|
| `0x103cd6c8` | `updateRequestFee(uint256)` | 901 | 0 | 100 |
| `0xdaf635de` | **`updateWithdrawFee(uint256)`** | **902** | **0** | **100** |
| `0x99fd908c` | `updateWithdrawWindow(uint256)` | 100 | 0 | 1 |
| `0x2eb6be66` | `updatePlasmaVaultAddress(address)` | 100 | 0 | 1 |
| `0xdf7843ae` | `releaseFunds(uint256,uint256)` | 200 | 0 | 100 |
| `0x5aa42e1c` | `canWithdrawFromRequest(address,uint256)` | 3 | 0 | 0 |
| `0xd8b3b0b4` | `canWithdrawFromUnallocated(uint256)` | 3 | 0 | 0 |
| `0x87ef0b87` | `setupContext(address)` | 5 | 0 | 5 |
| `0xdb99bddd` | `clearContext()` | 5 | 0 | 5 |

9 of 28 constants answer a non-zero role; the rest answer role 0 (unrestricted), which is
consistent with S106's "dispatch is the ABI" method applied to this contract.

### Who passes the `updateWithdrawFee` gate — OBSERVED, `eth_call` at block 26,740,723

```
live fee = 10,831,954,427,582,520 (1.083195 %); probing updateWithdrawFee(fee+1) and updateWithdrawFee(fee)
setter EOA 0x6d3b…e6e6   fee+1: OK | fee: OK
manager EOA 0xb7be…3459  REVERT AccessManagedUnauthorized(0xb7be…3459)
router                   REVERT AccessManagedUnauthorized(0x16d1…26fd)
poolsTreasury 0x558c…    REVERT AccessManagedUnauthorized(0x558c…b7e0)
stETH AmmTreasury 0x6339 REVERT AccessManagedUnauthorized(0x6339…eE4E)
stETH AM vault 0xB8a4…   REVERT AccessManagedUnauthorized(0xb8a4…715E)
CONTROL EOA 0x…DeaDBeef  REVERT AccessManagedUnauthorized(0x…DeaDBeef)
zero address             REVERT AccessManagedUnauthorized(0x0)

AccessManager.canCall(caller, 0xad88…, 0xdaf635de) -> (immediate, delay)
  0x6d3b…e6e6 -> [1, 0]        every other candidate -> [0, 0]
AccessManager.hasRole(902, account) -> (isMember, since)
  0x6d3b…e6e6 -> [1, 0]        every other candidate -> [0, 0]
```

`getTargetFunctionRole(mgr, updateWithdrawFee) = 902`; `isTargetClosed(mgr) = 0`;
`getTargetAdminDelay(mgr) = 0`; `getRoleGrantDelay(902) = 0`; `getRoleAdmin(902) = 100`;
`getRoleGuardian(902) = 2`.

### Separation of powers — OBSERVED

`hasRole(100, 0x6d3b…e6e6) = [0, 0]` — the fee setter is **not** the admin of its own role, so
it cannot grant/revoke role 902, cannot change the grant delay, and cannot re-point the target.
Role 100's admin is role 1 (super-admin); role 100's guardian is role 2. Membership of roles
100 and 1 is **not enumerable** from these getters (OZ v5 keeps no member list) ⇒ UNKNOWN;
resolving it needs the `RoleGranted` event graph on `0xa328…7238`, which needs an archive
`eth_getLogs` (drpc caps at 100 blocks — same wall as S2d/M-008).

### The setter is an EOA

`eth_getCode(0x6d3be3f86fb1139d0c9668bd552f05fcb643e6e6) = 0x` (0 bytes),
`getTransactionCount = 27,171` (active hot key). It is the same address that sent both
`updateWithdrawFee` transactions S98/M-356 dated (blocks 26,737,209 and 26,738,994).

### Verdict on M-395

- OBSERVED: the exit-fee lever of the stETH AM vault is **one EOA holding role 902 on
  AccessManager `0xa3281cd6…7238`, with grant delay 0 and execution delay 0** (no timelock,
  no multisig on this path), and that key is not the role's admin.
- INFERRED: this is the same "single-key operational lever" S109 suspected, now named and
  bounded. It is a **centralization observation, not a value discrepancy**: S110/M-396 shows
  any fee change only moves which honest monotone ceiling limits an instant withdrawal
  (`bound = ceil(idle/(1−fee))` vs `maxWithdraw`), never lets a party withdraw above fair
  value. No payable impact.
- SCOPE NOTE (OBSERVED): `0xad88f84c…` is **not** one of the 12 in-scope contracts
  (`state/engage/S1-SCOPE-MAP.md`); it is the Fusion vault dependency that supplies the
  `maxWithdraw` term inside the in-scope `AmmTreasuryBaseV2.getLiquidityPoolBalance()`. Any
  report built on it would be a dependency observation, not an in-scope bug.
- HYPOTHESIS (untested, needs archive logs): role 1 (super-admin) or role 100 membership may
  include a contract or multisig; if role 1 is also a hot EOA then *re-pointing the plasma
  vault* (`updatePlasmaVaultAddress`, role 100) is a single-key action that would move the
  in-scope treasury's AM valuation term. Not measured this tick.

---

## 3. M-399 (harness correctness) — a multi-word return collapsed into one integer reads as 2^256

First run of the new probe printed `canCall(setter) -> uint=115792089237316195423570985008687907853269984665640564039457584007913129639936`
(= 2^256). That is not a value: `canCall` returns `(bool immediate, uint32 delay)` = `(1, 0)`,
and the two ABI words were concatenated. Same defect would have printed `hasRole`'s
`(isMember, since)` pair as one number. Fixed before the measurement above: multi-word returns
are now printed word by word (`[1, 0]`). The first run's raw log is superseded in the same
snapshot directory.

---

## 4. New harness

```
RPC=https://eth.drpc.org python3 findings/harness/withdraw-manager-authority.py [block]
```

One command, read-only `eth_call`/`eth_getCode`/`eth_getStorageAt` only. Stages:
A shape (code size, EIP-1967 slots, immutables), B getter census + storage scan,
C `updateWithdrawFee` gate matrix, D pause surface, E `authority()` -> AccessManager ->
target role / delays / `canCall` / `hasRole`, F admin-role separation, G full role-gated
selector surface from the bytecode's PUSH4 constants.

Raw: `findings/snapshots/watch-s84-20261230T0422Z/` (`standing-watch.log`, `param-watch.log`,
`fee-watch.log`, `fee-edge.log`, `wm-authority.log`).

---

## 5. Standing conclusion

No payable vector. S28 stands. The last named UNKNOWN in the brief (M-395) is now closed with
a mechanism, a role id and a membership set; what remains open is only role-1/role-100
membership, which needs archive logs.
