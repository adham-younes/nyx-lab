# S165 — CLASS C-138 (the deployed runtime's literal storage-slot surface) NAMED, MEASURED, CLOSED NEGATIVE

Tick s138, `2027-01-02T04:2xZ`. Head **26,762,142** (`0x1985b9e`) at the alarm set, **26,762,143**
(`0x1985b9f`) for `param-watch` / `fee-event-series`, **26,762,172** for the code and storage reads.
Read-only: `eth_getCode` + `eth_getStorageAt`.
**No transaction, no fork, no mainnet write.** Stage `post_window_readonly` (grant G-5c3e21e6a836
expired 2026-12-25T04:45Z; renewal operator-held, `findings/RENEWAL-REQUEST.md`).

The brief carried **no open hypothesis**, the rebase is ~7.5 h away (due `2027-01-02T12:00:11Z`, 2,379
blocks short of the low edge at head 26,762,143), and the authority probe is next due **s139**. So the
tick spends its budget on brief item (k): a **new class**, named before measuring (rule 126), spanning
functions, with every route out of the property enumerated — and on a **lens whose blind spot differs
from every lens already used** (rule 169).

---

## M-601 — C-138 named: the property, the two existing lenses and their shared blind spot

**Class C-138 (named before measuring):** *every storage slot the DEPLOYED RUNTIME touches with a
constant (PUSHed) slot operand, and whether any of them lies outside the slot set the verified source
declares.*

Why this class and not another: all 164 findings so far were produced by exactly two lenses —
**source reading** (Sourcify v2, 13 implementations, cached) and **public getters** (`eth_call`). Both
are blind to the same thing:

| blind spot | source lens | getter lens | runtime lens (this tick) |
|---|---|---|---|
| a storage word written at a constant slot the source never names | blind | blind | **visible** |
| a slot whose on-chain content contradicts the declared type | blind | blind (no getter) | **visible** |
| state reachable only through a computed slot (mapping / loop) | visible | visible | blind (→ DYNAMIC bucket, counted) |

Routes out of the property (rule 126 — every route, not the interesting one):

* **R1** literal slot `< 1000` — base-contract chain: `Initializable` at 0, then one slot per base
  contract followed by a 50-slot gap, giving the observed ladder `0, 51, 101, 151, 201, 251, 252…262, 301`.
* **R2** literal slot in `[1_000_000, 1_000_064]` — the IPOR flat `StorageId` space
  (`slot = STORAGE_SLOT_BASE + ordinal`, `StorageLib.sol` / `StorageLibBaseV1.sol`, both
  `STORAGE_SLOT_BASE = 1_000_000`, both `// append only`, and their ordinals 0..8 agree verbatim:
  `Owner, AppointedOwner, Paused, PauseGuardian, ReentrancyStatus, RouterFunctionPaused,
  AmmSwapsLiquidators, AmmPoolsAppointedToRebalance, AmmPoolsParams`; `StorageLibBaseV1` appends
  `MessageSigner, AssetLensData, AssetGovernancePoolConfig, AssetServices` = 9..12).
* **R3** EIP-1967 implementation / admin / beacon slots — proxy machinery.
* **R4** **anything else** — the only bucket that could carry a finding.
* **R5** slot computed at run time (mapping `keccak(key . base)`, or a compiler loop over the flat
  space) — never a literal operand; counted, never classified.

## M-602 — L1: the census (13 runtimes, 266 literal sites, 1,158 computed sites)

```bash
RPC=https://eth.drpc.org python3 findings/harness/runtime-slot-literal-census.py
# raw: findings/snapshots/s138-runtime-slots/census.txt
```

Instrument self-check first, because a disassembler that is off by one byte produces fictional slots:
the stream is parsed with PUSH immediates skipped, and **every** `PUSH1/PUSH2` that feeds a `JUMP`/
`JUMPI` was resolved — **636 of 636 jump targets land on a `JUMPDEST`**, 0 misses, and the runtime
head is the standard `6080604052…` prologue with a `solc 0.8.20` CBOR tail. Selector control: all
**26** ABI selectors of the `AmmStorageBaseV1` runtime and **34 distinct / 46 of 47** `PUSH4`s of the
router dispatcher match the verified ABI, so the alignment is not accidental.

| contract | runtime | literal sites | computed sites | R4 unclassified | flat-base pushes |
|---|---|---|---|---|---|
| IporProtocolRouterEthereum | 20,089 B | **0** | 43 | 0 | 1 (pc 17,140) |
| AmmTreasuryBaseV2 stETH | 12,812 B | 11 | 39 | 0 | 1 (pc 10,465) |
| AmmTreasuryBaseV2 weETH | 12,812 B | 11 | 39 | 0 | 1 (pc 10,465) |
| AmmTreasury legacy USDC | 13,027 B | 10 | 39 | 0 | 1 (pc 10,949) |
| AmmTreasury legacy USDT | 13,027 B | 10 | 39 | 0 | 1 (pc 10,949) |
| AmmStorage legacy USDC | 24,312 B | 57 | 220 | 0 | 1 (pc 21,376) |
| AmmStorage legacy USDT | 24,312 B | 57 | 220 | 0 | 1 (pc 21,376) |
| AmmStorageBaseV1 weETH | 24,117 B | 40 | 198 | 0 | 0 |
| AmmStorageBaseV1 stETH | 19,928 B | 46 | 194 | 0 | 0 |
| ipUSDC / ipUSDT | 4,412 B | 6 / 6 | 31 / 31 | 0 | 0 |
| ipweETH / ipstETH | 5,577 / 4,027 B | 5 / 7 | 35 / 30 | 0 | 0 |
| **total** | — | **266** | **1,158** | **0** | 7 |

**OBSERVED:** every literal slot in all 13 runtimes is `< 1000` (`R1_BASE_CHAIN`). There is **not one**
literal SLOAD/SSTORE operand anywhere in `[1_000, 1_000_000)` and **not one** in the flat
`StorageId` space `[1_000_000, 1_000_064)`. **R4_UNCLASSIFIED = 0 across 13/13 contracts.**

## M-603 — L2: the slot numbers are verified by CONTENT, not assumed (two independent witnesses)

A slot number derived from a disassembly is a claim about an address; the content is the witness
(rule 201 in spirit: the number must be shown to name the thing). Raw reads:
`findings/snapshots/s138-runtime-slots/slot-witnesses.txt`.

**Witness A — USDC `AmmStorage` proxy `0xb3d1c1ab4d30800162da40eb18b3024154924ba5`** (legacy era):

| slot | value at head | reading |
|---|---|---|
| 201 | `0x…d92e9f039e4189c342b4067cc61f5d063960d248` | **`0xD92E9F039E4189c342b4067CC61f5d063960D248` — the IPOR owner EOA** (S8 impersonated exactly this address as the router owner) ⇒ slot 201 is the owner word |
| 251 | `0x0000000000000000000005620000000000000000000000000000000000000000` | `0x562 = 1378` at **byte offset 20** ⇒ `_lastSwapId = 1,378`, which is **independently** the S60/M-194 log-census open count for USDC |
| 255 | `0x00000000000012e9da168c43adb030 000000000000001358868b48d860ba4588` | two `uint128`s — the packed `Balance` word pair |
| 259 / 261 | `0x…696f888b0000…` / `0x…698d8dbf0000…` | `uint32` timestamps (`1,769,749,643` / `1,771,522,495`) packed at offset 12 |

**Witness B — weETH `AmmStorageBaseV1` proxy `0x77fe3a8e8d1d73df54ca07674bf1bd6c5841e3b5`** (BaseV1 era):

| slot | value at head | reading |
|---|---|---|
| 0 | `0x…01` | `Initializable._initialized = 1` |
| **151** | `0x…d92e9f039e4189c342b4067cc61f5d063960d248` | **the same owner EOA** ⇒ owner is at 151 in this era, not 201 |
| **201** | `0x…00` | `_lastSwapId = 0`, matching `getLastSwapId() = 0` measured at S164/M-597 |
| 51, 101, 216, 251, 256, 301 | all zero | unused gap-chain / declared-but-empty words |

The BaseV1 getter body decoded at the weETH implementation (`0x4f4f…ef8c`) **pc 1296–1313** is

```
JUMPDEST POP PUSH1 0xc9 SLOAD PUSH1 0x01 PUSH1 0xa0 SHL SWAP1 DIV PUSH4 0xffffffff AND
```

i.e. `(sload(201) >> 160) & 0xffffffff` — a `uint32` at byte offset 20 of slot **201**, which is
exactly the `_lastSwapId` word, and its value is 0. The legacy twin reads the same shape from slot
**251** and its value is 1,378.

**INFERRED:** the two eras do **not** share a layout — the same semantic field sits at a different
slot (`owner` 201 → 151, `_lastSwapId` 251 → 201). **OBSERVED:** no in-scope runtime reads the other
era's slot: the USDC/USDT implementation touches 201 and 251…262, the BaseV1 implementation touches
151 and 201…216, and no address touches both sets. A cross-era reader would be the loss shape; there
is none in scope.

## M-604 — L3: the flat `StorageId` space is reached only as a LOOP base (instrument limitation, measured)

The router has **zero** literal storage sites in a 20,089 B dispatcher — which at first looks like an
instrument failure, because `owner()` / `paused()` must read scalars at 1,000,000…1,000,005. The
census answers it: each runtime that uses the flat space pushes the base **exactly once**, and the
consumer is never `SLOAD`:

| contract | pc | pushed | next opcode |
|---|---|---|---|
| router | 17,140 | 1,000,000 | `0x82` DUP3 |
| treasury BaseV2 stETH / weETH | 10,465 | 1,000,000 | `0x82` DUP3 |
| treasury legacy USDC / USDT | 10,949 | 1,000,000 | `0x82` DUP3 |
| legacy AmmStorage USDC / USDT | 21,376 | 1,000,000 | `0x82` DUP3 |
| BaseV1 storages, ipTokens | — | none | — |

Router context at pc 17,138: `JUMPDEST PUSH0 PUSH3 0x0f4240 DUP3 PUSH1 0x0c DUP2 GT ISZERO PUSH2
0x4309 JUMPI …` — the base plus a **12-entry bound** compared in a loop, i.e. the flat space is walked
with a *computed* slot (`base + index`). **OBSERVED.** Consequence, and it is a real limitation of
this lens: the flat-space scalars land in the **DYNAMIC** bucket (1,158 sites) and are **not**
individually classified here. What this tick can therefore claim is narrow and stated as such: *no
literal slot outside the base-contract chain exists*; it does **not** claim "the flat space was
enumerated slot by slot".

## M-605 — verdict, and what is NOT closed

**C-138 CLOSED NEGATIVE, with a count and two content-verified witnesses.** 266 literal storage sites
across 13 deployed runtimes, **0** outside the base-contract chain, **0** in the flat `StorageId`
space; the slot numbers used for that statement were confirmed against on-chain content at two
independent proxies (owner EOA at 201 / 151; `_lastSwapId` 1,378 / 0 at 251 / 201). There is **no
hidden scalar storage** in the in-scope deployed code, and no in-scope contract reads across the two
eras' layouts.

**NOT closed (recorded, never flat):**

1. The 1,158 **computed** slot sites — mapping bases and the flat-space loop — are counted, not
   enumerated. Enumerating them needs the keys, which is a different instrument (log census /
   getter enumeration), not this one.
2. The **delegatecalled services** (`AmmPoolsService`, `AmmOpenSwapService`, …) are not among the 13
   addresses; their code runs in the router's storage context, so the router's *effective* storage
   surface is larger than the router's own runtime. The 0-literal result for the router is a
   statement about the dispatcher only.
3. **Third-party inlined code** (OZ, ABDKMathQuad) was read as a unit, not audited.
4. The **rebase** (2,379 blocks short of the low edge at head 26,762,143), `fee-edge-four-pool.py`
   (S157/M-574 trigger did not fire), and the **authority probe** (due s139) are **not measured** this
   tick.

**NOT PAYABLE. S28 stands.** Every number here is in-scope lane state, in-scope verified source, or an
instrument calibration; no route to value was found or is claimed.
