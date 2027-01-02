# S166 — C-139: the router's delegatecalled services (seam k-ii) — names resolved, ordinal ownership NOT decidable by disassembly, delegatecall target proven code-constant

Tick **s139**, `2027-01-02T04:4xZ`. Head **26,762,241** (`0x1985c01`) at the alarm set, **26,762,242** for
`param-watch` / `fee-event-series`, **26,762,247..250** for the resolve/disassembly reads.
Read-only: `eth_getCode`, `eth_call`, `eth_getStorageAt`. **No transaction, no fork, no mainnet write.**
Stage `post_window_readonly` (grant G-5c3e21e6a836 expired 2026-12-25T04:45Z; renewal operator-held,
`findings/RENEWAL-REQUEST.md`; the agent never issues/edits/extends a grant).

The brief had no open hypothesis, the stETH rebase is still ahead (`2027-01-02T12:00:11Z` frame; head
**2,273 blocks short** of the low edge 26,764,522 at 26,762,249), and the authority probe was due this tick
(done, M-612). Budget went to brief item **(k)(ii)** — the one named seam S165 could not close: the
services the router DELEGATECALLs are not among the 13 measured addresses but run in the router's storage
context.

---

## M-606 — C-139 named, and the address set resolved ON-CHAIN (8 services + 7 lenses)

**Class C-139 (named before measuring, rule 126):** *every storage word a router-delegatecalled service
touches is a word its own function group owns, and no service reachable from a permissionless selector
writes a governance word (`Owner`=0, `AppointedOwner`=1, `Paused`=2, `PauseGuardian`=3, `AmmPoolsParams`=8,
`AssetGovernancePoolConfig`=11); and the delegatecall TARGET for each selector is a code constant, not a
storage word.*

Routes out (every route, not the interesting one):

| route | what it means | verdict this tick |
|---|---|---|
| **R1** service literal-STOREs a governance ordinal | privilege escalation | **UNMEASURABLE by this lens** (M-607) |
| **R2** service literal-LOADs a governance ordinal and branches | gate bypass | **UNMEASURABLE by this lens** (M-607) |
| **R3** literal slot outside base chain **and** outside flat space | hidden state | **0 sites, CLOSED NEGATIVE** |
| **R4** slot computed at run time (mapping / inlined lib) | counted only | 137 sites across 8 services |
| **R5** dispatch target read from storage and mutable by a low-privilege caller | arbitrary delegatecall | **CLOSED NEGATIVE** (M-608) |

**OBSERVED (M-606):** the eight state-bearing services are returned by the router's own getters — never
hardcoded from memory, and each is a *content witness* because the getter is in the deployed ABI:

```bash
RPC=https://eth.drpc.org python3 findings/harness/service-slot-census.py
# raw: findings/snapshots/s139-service-slots-census.txt, findings/snapshots/s139-service-slots/services.json
```

| router getter | selector | address | runtime | literal sites | dynamic sites |
|---|---|---|---|---|---|
| `ammPoolsService()` | `0xfa8dea65` | `0x912ae5d95bd86f4ae6e580a0fa14a124c998f337` | 21,056 B | **0** | 2 |
| `ammOpenSwapService()` | `0x81e1176a` | `0x4ef45eccc64e4bb36b9c46b9ad353855a48016d1` | 12,655 B | **0** | 0 |
| `ammCloseSwapServiceUsdc()` | `0x7c6a87b8` | `0x9a9f60349e2da59250433276b3ef474f1f69f8e8` | 24,525 B | **0** | 3 |
| `ammCloseSwapServiceUsdt()` | `0x4ce5cc6b` | `0x11a02a63e9142ed929b9fd95357762fc7bab56f9` | 24,525 B | **0** | 3 |
| `ammCloseSwapServiceDai()` | `0xd2fdb662` | `0x735b3fbc2ea7fce1b4e17d9e50eceafe4e6fc3d9` | 24,525 B | **0** | 3 |
| `ammGovernanceService()` | `0xfad18f1c` | `0xb64f71300626499d3d9f8e87bfa34f50c75f0470` | 12,531 B | **0** | 86 |
| `stakeService()` | `0x542d2bf1` | `0x3790383f8685b439391dc1bc56f7b3f82236f6c7` | 6,471 B | **0** | 0 |
| `flowService()` | `0xe20953f6` | `0xd3486d81d52b52125b9fb1ae9d674645ece665ac` | 4,252 B | **0** | 0 |

Seven lenses resolved the same way (`ammPoolsLens`, `ammPoolsLensBaseV1`, `ammSwapsLens`, `ammCloseSwapLens`,
`assetManagementLens`, `liquidityMiningLens`, `powerTokenLens`). `getConfiguration()` returns **18** words,
a superset: it also carries the three asset addresses `stETH 0xae7ab965…d7fe84`, `weETH 0xcd5fe23c…59b7ee`,
`USDM 0x59d9356e…85508c`. The two USDT/USDC close-swap services differ from each other (`0x11a0…` vs
`0x9a9f…`) even though the meta-transaction lens is shared — the twins are **not** one address.

## M-607 — the census result: literal flat-space ordinal operands = **0** in all 21 runtimes, so R1/R2 are not decidable here

**OBSERVED:** across the eight service runtimes, `literal_slots()` returns **0 literal SLOAD/SSTORE sites**
and **137 dynamic sites**; `R4_UNCLASSIFIED = 0`; `SSTORE literal slots = []` for every one of the eight, so
`R1_GOVERNANCE_WRITE = []` — **and that empty result does not mean the services never write governance
state** (see below). Combined with S165 this makes **21 runtimes measured** (13 in-scope + 8 services) with
**266 + 0 = 266** literal sites and **1,158 + 137 = 1,295** computed sites.

**Why literal is 0 — measured, not assumed.** Walking `ammPoolsService` around its single flat-base push:

```
   9739 0x5b            JUMPDEST
   9740 0x5f            PUSH0
   9741 0x62 0xf4240    PUSH3 1_000_000          <- the flat base
   9745 0x82            DUP3                     <- consumed as arithmetic input, not as SLOAD operand
   9746 0x60 0x08       PUSH1 8
   9748 0x81            DUP2
   9749 0x11            GT                       <- ordinal > 8 ?
   9750 0x15            ISZERO
   9751 0x61 0x2622     PUSH2 0x2622 / JUMPI     <- revert if outside 0x08
   9755 ... 0x61 0x515b  JUMP                     <- into the inlined StorageLib body with slot as an ARGUMENT
```

The ordinal is a **function argument of the inlined `StorageLib` accessor** (the same shape S165/M-604 found
in the router at pc 17,140 and in the treasuries at 10,465 / 10,949), so `slot = 1_000_000 + ordinal` is
materialised as a non-folded sum on the stack and **never** appears as a literal `SLOAD`/`SSTORE` operand.

**INFERRED:** therefore C-139's R1 and R2 can only be adjudicated at the **call sites** — which ordinal each
function passes into the lib — i.e. from source, not from bytecode. That is a *labelled limit of the lens*,
not a negative result: `SSTORE literal slots = []` must never be quoted as "the services write no
governance state".

**Sharpening that came free:** the `ammGovernanceService` carries **86** of the 137 dynamic sites in 12,531 B
while `ammPoolsService` carries only **2** in 21,056 B, and `ammPoolsService` has **9 CALL + 10 STATICCALL**
sites. So the pool logic reaches state through *calls*, not through its own storage — consistent with
S1's architecture (state in `AmmStorage`, which S164/M-595..M-600 already closed).

## M-608 — the delegatecall TARGET is a code constant: R5 CLOSED NEGATIVE (with one honest gap)

The router implementation `0xcc735caf…61d6` (20,089 B runtime) contains **exactly one** `DELEGATECALL`
(0xF4) site, at **pc 17,234**, and its target is taken off the stack:

```
  17219 0x61 0x4e06  PUSH2 0x4e06 / JUMP   <- helper call returns with the target already on the stack
  17223 0x5b         JUMPDEST
  17224 0x5f         PUSH0
  17225 0x60 0x40    PUSH1 0x40 / MLOAD
  17228 0x80 0x83 0x03 0x81 0x85   DUP1 DUP4 SUB DUP2 DUP6     <- target is stack slot 6
  17233 0x5a         GAS
  17234 0xf4         DELEGATECALL
```

**OBSERVED:** the router runtime contains **zeros** occurrences of any service address as a `PUSH20`
(`0x73`) operand — 0 for all eleven addresses. **OBSERVED:** each of those eleven addresses appears **3–6
times** as a *zero-padded* `PUSH32` (`0x7f`, twelve leading zero bytes) code constant — the shape solc
gives a `constant` address in a constant table:

| address | zero-padded `PUSH32` sites | pcs |
|---|---|---|
| `ammPoolsService` | 4 | 1785, 3246, 6099, 11684 |
| `ammOpenSwapService` | 4 | 1485, 2478, 4609, 8881 |
| `closeSwapServiceUsdc` | 3 | 1605, 2427, 4967 |
| `closeSwapServiceUsdt` | 3 | 852, 1545, 4866 |
| `closeSwapServiceDai` | 3 | 1665, 2949, 5068 |
| `ammGovernanceService` | 4 | 1845, 3297, 7186, 8769 |
| `stakeService` | 3 | 956, 2085, 6737 |
| `flowService` | 3 | 2025, 3082, 6982 |
| `stETH` | 6 | 2145, 2632, 3666, 4739, 5390, 9756 |
| `weETH` | 4 | 681, 2205, 5687, 9841 |
| `USDM` | 4 | 2265, 3133, 6277, 9927 |

**INFERRED (R5 closed):** with one delegatecall site whose target arrives from code-constant pushes, and
`impl_drift = 0` at this head (M-609), **no storage word can redirect a router delegatecall target**. An
"arbitrary delegatecall" bug on this dispatcher would require a mutable target; there is none.

**The honest gap (not closed, recorded):** per-selector *reachability* — that the target for selector *S* is
the constant at pc *X* — needs stack dataflow, which this lens does not do. So the claim is "targets are code
constants", not "each selector's target is the constant I listed". `getConfiguration()` returning all 18
words is consistent with, and does not prove, the table reading.

## M-609 — per-tick alarm set GREEN (5 sub-probes rc=0) and the two moving counters

```bash
bash findings/harness/standing-watch.sh s139      # head 0x1985c01 = 26,762,241
RPC=https://eth.drpc.org python3 findings/harness/param-watch.py
python3 findings/harness/fee-event-series.py
```

* **OBSERVED:** `WATCH 0x1985c01 | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0
  emerg_not_owner=0`, five sub-probes `rc=0`, pause **24 paused / 52 not-paused of 76** selectors,
  `WIRING GREEN`, surplus `708.639481` (USDC) / `898.585890` (USDT) — both byte-identical to s65..s138.
* **OBSERVED:** `PARAM 0x1985c01 | keys=75 drift=1 new=0`; the single drift line is
  `withdrawManager.getWithdrawFee: 9271774321361920 -> 7368655560654280`, the **already-recorded s130 move**
  (rule 180), not a new event.
* **OBSERVED:** `FEE-SERIES 26762242 | withdraw_fee_moves=0 | request_fee_moves=0 |
  last_withdraw_move=26761323 | window=[26762144, 26762242]` — **0 moves over 99 blocks**, so fee
  **0.736866 %** (`7,368,655,560,654,280`) set at 26,761,323 has now held **919 blocks**. Cursor 26,762,242.
* **OBSERVED:** stETH `float = 0.025635320984763933` is **bit-identical to s129..s139** ⇒ no rebase since
  26,757,377. The rebase is **2,273 blocks short** of the low edge at head 26,762,249 — **not occurred**,
  and not adjudicated here (M-576 adjudicated; rules 98/191 forbid re-checking at head).
* `pycryptodome` **and** `requests` absent at container start again (**23rd** consecutive tick, s117..s139);
  installed before the set.

## M-610 — authority probe s139 (3-tick cadence s136 → s139): same shape, and a role census that is new

```bash
RPC=https://eth.drpc.org python3 findings/harness/withdraw-manager-authority.py
```

* **OBSERVED:** WithdrawManager `0xad88f84c…ee79` is **not a proxy** (8,872 B, all three EIP-1967 slots
  empty). `updateWithdrawFee` (`0xdaf635de`) accepts a **changed** value **only** from the setter EOA
  `0x6d3b…e6e6`; the other seven candidates (manager EOA, router, poolsTreasury, stETH treasury, stETH AM
  vault, control EOA, zero) revert `0x068ca9d8` = `IPOR_014`. **No membership change** since s136 ⇒ per
  rule 84 no crawler re-run.
* **OBSERVED (new this run):** the One-Shot `authority()` is the **AccessManager
  `0xa3281cd6a4b7e4d324ba06be334861e867fa7238`** (18,539 B); `getTargetFunctionRole(mgr,
  updateWithdrawFee) = 902`, `getRoleAdmin(902) = 100`, `getRoleGuardian(902) = 2`, grant delay 0,
  `isTargetClosed(mgr) = 0`, and `hasRole(100, ·) = false` for all eight candidates.
* **OBSERVED:** of the **28** `PUSH4` constants in the manager's runtime, **9** answer a non-zero role:
  roles **3, 3, 5, 5, 100, 100, 200, 901, 902**. Selector→signature for those nine is **not resolved** in
  this run (`0xdf7843ae → role 200` and `0x103cd6c8 → role 901` are the two that are neither the known 902
  setter nor a 3/5 pause-style role) — carried to the brief as an open, bounded question.

## M-611 — NOT measured (recorded, never flat)

* The stETH rebase (2,273 blocks short) — the alarm-set `float` is the log-free detector and it did not move.
* `fee-edge-four-pool.py` — S157/M-574's trigger (fee moves / `idle` moves / AM `totalSupply` moves) did not
  fire; re-pinning is forbidden until it does.
* Per-selector delegatecall reachability (needs stack dataflow, a new instrument).
* C-139 R1/R2 ordinal ownership (needs call-site analysis in source; the eight services are **not** among the
  13 Sourcify-cached addresses, so this needs its own verification pass).
* The nine unresolved role-gated manager selectors.
* Third-party inlined code; the 1,295 computed-slot sites.

**NOT PAYABLE; S28 stands.** Every number read this tick is in-scope lane state, in-scope verified source,
in-scope router runtime bytecode, or the router's own service table.
