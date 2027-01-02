# S164 — CLASS C-137 (pagination / offset index algebra) NAMED, MEASURED, CLOSED NEGATIVE

Tick **s137**, 2027-01-02T04:0xZ, stage `post_window_readonly`, read-only (`eth_call` + Sourcify v2
cache), **no tx, no fork**. Alarm set pinned head **26,762,047**; the L2 boundary probe ran at head
**26,762,071**.
Harness: `findings/harness/pagination-index-algebra.py` (one file, four lenses).
Raw: `findings/snapshots/s137-20270102T0402Z/pagination-index-algebra.txt` (84 lines).
Command: `python3 findings/harness/pagination-index-algebra.py`

This tick closed the one un-classed seam S163 left visible (brief item (k)).

---

## M-595 — C-137 named: the class, its three arithmetic sites and its four routes

**The class (named before measuring, rule 126):** *every position computed in the swap-id registry* —
the page size, the position inside a per-account `uint32[]` array, and the index written into the swap
struct — and whether any of them can address the wrong element.

Sites, all in the two AmmStorage twins (verified source, Sourcify v2 `runtimeMatch=match`):

| # | site | file:line |
|---|---|---|
| 1 | `PaginationUtils.resolveResultSetSize(total, offset, chunk)` | `lib/ipor-protocol/contracts/libraries/PaginationUtils.sol:5` (V2) / inline copy `AmmStorageBaseV1.sol:164` (V1) |
| 2 | `getSwapIds` cross-array walk `offset + i - payFixedLength` | `AmmStorage.sol:226-237` / `AmmStorageBaseV1.sol:5319-5330` |
| 3 | `_getPositions` `id = ids[i + offset]` | `AmmStorage.sol:456-462` / `AmmStorageBaseV1.sol:5462-5468` |
| 4 | append `idsIndexLocal = ids.length` and swap-and-pop `idsIndex` rewrite | `AmmStorage.sol:569,572,580,606-618,625-638` |

Routes out of the property "a page addresses only live ids, once each, and `idsIndex` names the
element's own slot":

- **R1** index arithmetic → out-of-bounds read (**revert only**)
- **R2** page partition → duplicate or omitted id (**wrong answer**)
- **R3** `idsIndex` drift → the pop moves the wrong element (**wrong answer** + orphan id)
- **R4** direction tag → an id returned with the wrong direction (**wrong answer**)

OBSERVED (static): the library is `internal pure`, so it is inlined into both twins and the V1 copy is
**byte-identical logic** (`offset > total → 0`; `offset + chunk < total → chunk`; else `total - offset`).
`MAX_CHUNK_SIZE = 50` in `AmmStorageBaseV1.sol:160` and behaviourally confirmed deployed (below).
OBSERVED: `_lastSwapId` is **`uint32`** (`AmmStorage.sol:41`), so `_lastSwapId++` reverts at 2^32-1 and
the `uint32 id = _lastSwapId` assignment (`:562`) is **not** a truncating cast — a narrowing-cast route
into this class does not exist (consistent with S162/M-588).

---

## M-596 — L1 MODEL: the three index sites are correct for every combination in a bounded domain

OBSERVED (`# L1 MODEL`): exhaustive model of `resolveResultSetSize` + the `getSwapIds` walk +
`ids[i+offset]`, over payFixedLen 0..6 × receiveFixedLen 0..6 × chunk 1..8 × offset 0..total+2, plus the
consecutive-page partition at chunk ∈ {1,2,3,50}:

```
CASES 3528 | VIOLATIONS 0 | OOB 0
RESULT L1 PASS
```

INFERRED: for `resultSetSize = min(chunk, total - offset)` the walk keeps `offset + i < total`, hence
`offset + i - payFixedLength < receiveFixedLength` — the two-array index arithmetic cannot leave its
array. The `else` branch of `resolveResultSetSize` is only reached with `offset <= total`, so
`total - offset` never underflows.

---

## M-597 — L2 DEPLOYED: the boundary and the deployed `MAX_CHUNK_SIZE` are measured on all three in-scope storages

OBSERVED. The storage proxies were resolved **on-chain**, not by hand: the first draft used the
addresses in `S1-SCOPE-MAP.md`, which are the **implementations** for USDC/USDT — the known trap, and it
showed up exactly as recorded: the implementation answered `getLastSwapId = 0` for a pool with 1,378
swaps. `router.getAmmGovernancePoolConfiguration(asset)[2]` (index verified behaviourally at s82) gives:

| asset | AmmStorage proxy | era | `getLastSwapId()` |
|---|---|---|---|
| USDC | `0xb3d1c1ab4d30800162da40eb18b3024154924ba5` | AmmStorage (V2, 0.62) | **1378** |
| USDT | `0x364f116352eb95033d73822ba81257b8c1f5b1ce` | AmmStorage (V2, 0.62) | **463** |
| weETH | `0x77fe3a8e8d1d73df54ca07674bf1bd6c5841e3b5` | AmmStorageBaseV1 (V1, 0.67) | **0** |

OBSERVED cross-check: 1,378 USDC and 463 USDT ids are **exactly** the open counts S60/M-194 derived
from logs — the id counter and the log census agree on both pools, and weETH never opened a swap.

Boundary behaviour, identical on all three (`chunkSize` = 0 / 50 / 51, offset 0 / 1):

```
getSwapIds chunk=0  -> REVERT execution reverted: IPOR_009   (CHUNK_SIZE_EQUAL_ZERO)
getSwapIds chunk=50 -> OK totalCount=0, empty array
getSwapIds chunk=51 -> REVERT execution reverted: IPOR_010   (CHUNK_SIZE_TOO_BIG)
getSwapIds offset=0 chunk=1 -> OK totalCount=0
getSwapIds offset=1 chunk=1 -> OK totalCount=0  (offset > total branch)
getSwapsPayFixed / getSwapsReceiveFixed off=0 chunk=50 -> OK totalCount=0
RESULT L2 PASS
```

OBSERVED: both pools' registries are **empty at head** (`totalCount = 0` for every account probed), which
re-confirms S23/M-071 and M-589's empty books from the id side. INFERRED: the only page a *current* caller
can obtain is the empty page, so head state alone cannot exercise the cross-array walk — that is why L4
goes to a historical block.

---

## M-598 — L4 LIVE: the cross-array walk is measured on a genuinely MIXED registry, and it is exact

OBSERVED. Buyer addresses were obtained with **getters only** (`getSwap(direction, id).buyer`), never from
logs; the block was then chosen by scanning `getSwapsPayFixed`/`getSwapsReceiveFixed` totals for an account
holding ids in **both** arrays at the same block.

**Pin 1 — block 23,700,000 (`0x169a220`), buyer `0x96900ee60c4e20f61d5b08c5608c52a1cd9c18ff`:**

```
getSwapIds totalCount=3 len=3 | payFixed total=2 len=2 | receiveFixed total=1 len=1
CONCAT MATCH getSwapIds==[payFixed ids, receiveFixed ids]: True
IDSINDEX position-consistent: payFixed 2/2, receiveFixed 1/1
PARTITION chunk=1: pages==full True (3 ids)
PARTITION chunk=2: pages==full True (3 ids)
PARTITION chunk=3: pages==full True (3 ids)
PARTITION chunk=5: pages==full True (3 ids)
PARTITION chunk=50: pages==full True (3 ids)
MIXED PAGE offset=1 chunk=2 -> [(1374, 0), (1372, 1)] (expect [(1374,0),(1372,1)]): True
BOUNDARY offset=3: len=0 ; offset=4: len=0
```

The mixed page is the decisive line: offset 1 with chunk 2 returns **the last pay-fixed id and the first
receive-fixed id in one page**, i.e. the `offset + i - payFixedLength` branch produced the right element,
tagged `direction=1`.

**Pin 2 — block 24,100,000 (`0x16fbca0`), buyer `0xfd9f45f118f0a6aaa0eb1491576e79e6899c4e35`:**
`totalCount=2`, payFixed 2 / receiveFixed 0, concat match True, `idsIndex` 2/2, all five partitions
reproduce the full list, offsets 2 and 3 empty.

OBSERVED (byproduct, and it explains an apparent contradiction): at block 26,705,920 the same buyers'
registries are **empty** while `getSwap(direction, id)` still returns fully populated structs for ids
1341..1378 with `state = 0`. `IporTypes.SwapState` is `{INACTIVE, ACTIVE}` (`IporTypes.sol:7-10`), so
those are **closed** swaps whose struct fields survive the close — `_updateSwapsWhenClosePayFixed` flips
only `state` (`AmmStorage.sol:616`) — while the id was correctly popped from the account array. A
"struct still readable" observation is therefore **not** evidence of an orphan id; the array is the
authority and it was empty.

---

## M-599 — L3 CALLERS: no in-scope contract consumes a page on-chain; the class is lens-only

OBSERVED, over every cached verified source (`findings/snapshots/.sourcify-cache/*.json`, de-duplicated
per file content):

```
## getSwapIds(          occurrences=7  non-declaration=0
## getSwapsPayFixed(    occurrences=7  non-declaration=0
## getSwapsReceiveFixed(occurrences=7  non-declaration=0
## _getPositions(       occurrences=9  non-declaration=6   (all 6 are the internal call sites inside the two twins)
```

All seven `getSwapIds` occurrences are the declaration + the interface declaration across copies; **no
contract body calls it**. INFERRED: the pagination surface has exactly one consumer class — off-chain
lenses — so R1..R4 can only produce a wrong answer in a client, never a state change.

**Payable impact: none.** There is no route from any site in this class to a value path: the only
value-moving functions in the twins (`addLiquidityInternal`, `subtractLiquidityInternal`,
`updateStorageWhenOpenSwap*`, `updateStorageWhenCloseSwap*`) are `onlyRouter` and take a swap id, not an
offset or a chunk; `idsIndex` is used only to maintain the array. R3 would be the only candidate with a
state consequence and the pop invariant was measured exact at both pins (`3/3` and `2/2`).

---

## M-600 — Alarm set s137

OBSERVED (`standing-watch.sh s137` at `0x1985b3f` = 26,762,047):

```
WATCH 0x1985b3f | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0 emerg_not_owner=0
stETH supply=26.099860015917816652 float=0.025635320984763933 AM=31.437949804685837070 LP=30.391814866294686795 coverage=1.035265x
weETH supply=0.438684912160995870 float=0.486320372188819783 AM=0.000000000000000000 LP=0.486320372188819783 coverage=1.000000x
USDC  supply=70196.480104 float=2750.208094 AM=90604.699234 LP=92646.267847 surplus=708.639481 coverage=1.007649x
USDT  supply=12839.637171 float=751.222950 AM=17205.308120 LP=17057.945180 surplus=898.585890 coverage=1.052678x
# SUMMARY 24 paused / 52 not-paused of 76 state-changing selectors
WIRING GREEN
```

- `float = 0.025635320984763933` **bit-identical to s129..s136** ⇒ **no rebase** since block 26,757,377
  (the rebase is due 2027-01-02T12:00:11Z; the head was 2,475 blocks short of the low block edge at this pin).
- five sub-probes `rc=0`; surplus byte-identical to s65..s136.
- `PARAM 0x1985b3f | keys=75 drift=1 new=0` — the drift is the **already-recorded** s130 fee move
  (`getWithdrawFee 9271774321361920 -> 7368655560654280`), rule 180.
- `FEE-SERIES 26762047 | withdraw_fee_moves=0 | request_fee_moves=0 | last_withdraw_move=26761323 |
  window=[26761944, 26762047] | events=0` ⇒ fee **0.736866 %** (`7,368,655,560,654,280`) set at
  26,761,323 has held **724** blocks; cursor advanced to 26,762,047.
- `pycryptodome` **and** `requests` absent at container start for the **21st** consecutive tick
  (s117..s137); installed `Crypto 4.8.1` / `requests 2.34.2` before the set.

NOT measured this tick (recorded, never flat): the rebase (not yet due); the authority probe (due **s139**);
`fee-edge-four-pool.py` (S157/M-574 trigger did not fire — fee, stETH `idle` and AM `totalSupply` all
unmoved); third-party inlined code.

---

## Verdict

**C-137 CLOSED NEGATIVE.** The registry index algebra is correct in the model (3,528 cases, 0 violations,
0 out-of-bounds), correct in the deployed V2 storage on a mixed registry at two historical pins (concat
exact, `idsIndex` position-exact 5/5 ids, mixed page crossing the array boundary exact, all partitions
exact, both boundary offsets empty), and **unreachable from any on-chain consumer**. Not payable; S28
stands. Every number read is in-scope lane state, in-scope verified source, or an instrument calibration.
