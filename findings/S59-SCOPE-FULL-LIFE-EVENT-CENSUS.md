# S59 — Full-life event census of the whole scope (M-190) — tick 2026-12-27T05:10Z, stage post_window_readonly + privileged-op attribution (M-191) + governance parameter history (M-192)

Tick: 2026-12-27T04:21Z–05:10Z · stage `post_window_readonly` · head pin **26,719,253** (measured) / 26,719,292–301 (attribution reads)
Read-only throughout: `eth_blockNumber`, `eth_getLogs`, `eth_getCode`, `eth_call`, `eth_getStorageAt`,
`eth_getTransactionByHash`, `eth_getTransactionReceipt`. **No fork, no transaction, no gate operation, no wrapper.**

Work item `s32_scope_full_life_census`. Why this and not another watch tick: every activity census so far covered a
*window* (5,000 blocks = M-177, 100,000 blocks = M-180). Nobody had ever censused the **entire life of all 12
in-scope addresses with no topic filter**, so the set of event classes the scope can emit, and the complete history of
privileged operations, was still unmeasured. M-179/M-182 made this possible (keyless archive `eth_getLogs`).

---

## 0. Premise and method (OBSERVED)

New harness `findings/harness/scope-full-life-event-census.py` (keccak-256 implemented locally, no wheels; self-test
against `Transfer`/`Approval`/empty-string hashes passes) plus `privileged-event-attribution.py`.

One filter per window: `{"fromBlock","toBlock","address":[<all 12 in-scope addresses>]}` **with no `topics` key**, i.e.
every event class. Windows of 10,000 blocks, JSON-RPC batches of 10–20 per POST, resumable JSONL.

```
python3 findings/harness/scope-full-life-event-census.py abi        findings/snapshots/scope-census-20261227T0421Z/topics.json
python3 findings/harness/scope-full-life-event-census.py census 15000000 26719253 \
        findings/snapshots/scope-census-20261227T0421Z/census.jsonl 20      # then resume 10 after one stalled batch
python3 findings/harness/scope-full-life-event-census.py summarize  .../census.jsonl .../topics.json
python3 findings/harness/topic-resolve-4byte.py .../topics.json <17 unknown topic0 hashes>
python3 findings/harness/privileged-event-attribution.py .../census.jsonl .../topics.json
```

Event names: 16 classes came from Sourcify v2 ABIs of the 12 addresses (`fields=abi`), 14 more from
4byte.directory **verified locally** (keccak(sig) == topic0, all 17 candidates matched or were rejected), 2 from event
declarations in the public IPOR repo (`git clone --depth 1 https://github.com/IPOR-Labs/ipor-protocol`). Table:
`topics.json` (33 signatures). Every name used below was verified by recomputing its hash.

## 1. Completeness (OBSERVED)

```
windows_ok=1172 logs=19801 gaps=0        # range [15,000,000 .. 26,719,253], contiguous, 0 failed windows
```

The 12-address filter reproduces **all four previously measured ipToken ledgers exactly**, per token, to the log:

| token | this census Transfer | S56/S57 | mint/burn this census | S56/S57 |
|---|---|---|---|---|
| ipUSDC | 4,190 | 4,190 (M-184) | 1,417 / 1,227 | 1,417 / 1,227 |
| ipUSDT | 2,516 | 2,516 (M-185) | 676 / 680 | 676 / 680 |
| ipstETH | 827 | 827 (M-182) | 247 / 219 | 247 / 219 |
| ipweETH | 175 | 175 (M-183) | 46 / 47 | 46 / 47 |

Additionally the per-window counts of ipUSDC `Transfer` were compared against the S57 ledger file
(`findings/snapshots/ledger-20261227T0345Z/ipUSDC-windows.jsonl`): **1,172 windows compared, 0 differing windows,
4,190 = 4,190**. A single address-filtered run therefore agrees with four independent prior runs → the multi-address
filter is not dropping logs (the "10-address cap" trap of M-179 applies to publicnode, not to this endpoint).

## 2. Event classes ever emitted inside the scope (OBSERVED) — `event-classes.txt`

26 resolved classes + 1 unresolved. Full per-address breakdown in `summary-final.txt`.

| class | logs | txs | #addresses | first blk | last blk |
|---|---|---|---|---|---|
| Transfer | 7,708 | 7,571 | 4 | 15,352,412 | 26,625,218 |
| Mint | 2,386 | 2,385 | 4 | 15,352,412 | 25,092,385 |
| Burn | 2,173 | 2,171 | 4 | 15,357,436 | 26,506,246 |
| CloseSwap (7-arg, legacy) | 1,669 | 1,597 | 2 | 15,356,004 | 18,310,010 |
| OpenSwap (9-arg, legacy) | 1,878 | 1,878 | 3 | 15,353,142 | 24,238,880 |
| Approval | 1,853 | 1,728 | 4 | 16,176,182 | 26,536,887 |
| Redeem (9-arg, legacy) | 713 | 709 | 1 | 18,334,661 | 26,506,246 |
| RedeemStEth | 219 | 219 | 1 | 18,359,941 | 26,033,404 |
| CloseSwap (6-arg, BaseV1) | 384 | 360 | 1 | 18,361,334 | 24,848,568 |
| ProvideLiquidity (legacy) | 206 | 206 | 1 | 18,333,817 | 25,092,385 |
| **UNKNOWN 0x8534de2e…** | **172** | **172** | **1** | 18,812,271 | 24,647,780 |
| ProvideLiquidityStEth | 151 | 151 | 1 | 18,334,162 | 24,848,559 |
| ProvideLiquidityEth | 96 | 96 | 1 | 18,326,414 | 25,049,470 |
| Upgraded | 45 | 35 | 8 | 15,346,571 | 23,876,361 |
| SwapUnwind | 28 | 28 | 1 | 18,497,888 | 23,463,900 |
| OwnershipTransferred | 24 | 22 | 12 | 15,346,522 | 19,341,732 |
| AmmPoolsParamsChanged | 17 | 11 | 1 | 18,307,313 | 24,598,196 |
| AmmAppointedToRebalanceChanged | 15 | 15 | 1 | 18,307,370 | 18,307,384 |
| AppointedToTransferOwnership | 12 | 12 | 12 | 15,346,919 | 19,339,076 |
| Initialized(uint8) | 8 | 8 | 8 | 15,346,571 | 19,339,061 |
| JosephChanged | 8 | 7 | 6 | 15,346,846 | 18,333,744 |
| Paused / Unpaused | 7 / 7 | 7 / 7 | 2 | 15,346,639 | 17,810,879 / 17,864,576 |
| PauseGuardiansAdded | 7 | 4 | 7 | 18,307,273 | 19,339,072 |
| AmmSwapsLiquidatorChanged | 5 | 5 | 1 | 18,307,365 | 23,876,361 |
| AutoUpdateIporIndexThresholdChanged | 4 | 4 | 2 | 16,469,310 | 16,790,931 |
| MiltonChanged / MiltonSpreadModelChanged | 2 / 2 | 2 / 2 | 2 | 15,346,881 | 16,232,041 |
| TokenManagerChanged | 2 | 2 | 2 | 18,307,280 | 19,339,073 |

**Unresolved class (honest gap).** `0x8534de2e250e111b80b34e6e91e687d99262e65a434f09c1433f9a9a21335beb`, 172 logs,
router only, `18,812,271 .. 24,647,780`. Not in 4byte.directory, not in any router/treasury/storage/ipToken ABI
(Sourcify v2, all 7 historical router impls tested), not in the public repo HEAD's 34 event declarations. Empirically
attributed instead: its 172 emitting txs carry selector **`0xa9c659c3` = `openSwapPayFixed28daysStEth`** (7 of 10
sampled) or **`0xa8e36d85` = `openSwapReceiveFixed28daysStEth`** (3 of 10), so it is the *stETH open-swap* event class
(S23/S31 selector table). First emission coincides with the router upgrade at 18,812,221 that introduced it.
⇒ OBSERVED: stETH swaps were opened 172 times by external EOAs; the event **name** stays UNKNOWN.

## 3. Measurement that corrects the "inert scope" reading (M-190)

- OBSERVED: over its **full life** the scope processed **1,878 `OpenSwap` + 2,053 `CloseSwap` + 713+219 `Redeem`
  + 206+151+96 `ProvideLiquidity*` + 28 `SwapUnwind` + 172 stETH opens** — it was an actively used protocol, not an
  empty shell.
- OBSERVED: the **last protocol operation** in the entire scope is `Redeem` **@26,506,246** (pairing `Burn(ipUSDC)`
  in the same block range); the **last scope log of any kind** is the third-party Balancer proportional exit
  `Transfer` **@26,625,218** (M-180). `Mint` stops at 25,092,385, `Approval` at 26,536,887, `Paused/Unpaused` at
  17,810,879/17,864,576, `Upgraded` at 23,876,361.
- INFERRED: M-177/M-180's "0 events / 4 logs in the last 14 days" is *not* a sign the scope was never used — it dates
  the **shutdown** to ~207k blocks (~29 d) before head, i.e. the protocol has been idle since ≈26.5M.

## 4. Privileged-op attribution over the full history (M-191)

`privileged-event-attribution.py`: 165 privileged logs / **118 unique txs**, every tx resolved to sender **and** target.

```
(sender -> tx.to) pairs, with tx counts:
  0xaf7ccc20ac512780b6245ff16ab60174ddedf306 -> 0xd92e9f039e4189c342b4067cc61f5d063960d248  txs=38
  0xf2c6a2225be9829ed77263b032e3d92c52ae6694 -> 0x16d104009964e694761c0bf09d7be49b7e3c26fd  txs=25
  0xf2c6a2225be9829ed77263b032e3d92c52ae6694 -> (create)                                     txs=12
  0xa21603c271c6f41cdc83e70a0691171ebb7db40a -> 0xd92e9f039e4189c342b4067cc61f5d063960d248  txs=9
  0xf2c6a2225be9829ed77263b032e3d92c52ae6694 -> 0x1370…7Dc9 / 0x28BC…b687 (treasuries)          txs=4 / 4
  0xaf7ccc20ac512780b6245ff16ab60174ddedf306 -> 0xf6a9bd8f6dc537675d499ac1ca14f2c55d8b5569  txs=4
  0xf2c6a2225be9829ed77263b032e3d92c52ae6694 -> 0xB3d1…4ba5 / 0x364f…B1CE (storages)            txs=3 / 3
  0xf2c6a2225be9829ed77263b032e3d92c52ae6694 -> 0x7c0e…1a88 / 0x9Bd2…edC6 (ipTokens)            txs=2 / 2
  0xaf7ccc20ac512780b6245ff16ab60174ddedf306 -> 0x40a2accbd92bca938b02010e17a5b8929b49130d  txs=2
  0xf2c6a2225be9829ed77263b032e3d92c52ae6694 -> 0x6339…eE4E / 0xcC2f…4196 (treasuries)          txs=2 / 2
  0xf2c6a2225be9829ed77263b032e3d92c52ae6694 -> 0xc404…1F0c / 0xaC5B…6125 (ipTokens)            txs=2 / 2
  0xf2c6a2225be9829ed77263b032e3d92c52ae6694 -> 0x77Fe…e3b5 (weETH storage)                      tx=1
  0x1d682c7edc203b8a17dc9b8b96cbf1e2ef5b5645 -> 0xf6a9bd8f6dc537675d499ac1ca14f2c55d8b5569  tx=1
distinct senders: 0xf2c6…6694 (64 txs), 0xaf7c…f306 (44), 0xa216…b40a (9), 0x1d68…5645 (1)
```

Characterisation (each step measured, not assumed):

- OBSERVED: `eth_getCode` — `0xf2c6…6694`, `0xaf7c…f306`, `0xa216…b40a`, `0x1d68…5645` are **EOAs**; `0xD92E…D248`
  (the `owner()` of all 8 proxies per M-009) is a **contract, 6,558 B**.
- OBSERVED: the tx that made the most recent governance change (`AmmPoolsParamsChanged`, stETH, 24,598,196,
  `0xde942873…b46674`) has `from=0x1d68…5645`, `to=0xf6a9…5569`, `input` selector **`0x6a761202` = Gnosis
  `execTransaction(...)`** whose first argument is **`0x000…d92e9f039e4189c342b4067cc61f5d063960d248`** — i.e. the
  Safe executes a call *to the owner contract*.
- OBSERVED: `0xf6a9…5569` runtime = **171 B**, and `masterCopy()` (`0xa619486e`) returns
  `0x000…0ff51a5898e281db6dfc7855790607438df2ca44b` ⇒ Gnosis Safe proxy pattern (delegatecall to singleton).
- OBSERVED: `0x40a2accbd92bca938b02010e17a5b8929b49130d` successfully executed a 6-call batch
  (`0xf49e5b3f…c5758b8`: USDC treasury, USDC storage, USDT treasury, USDT storage, router upgrades at 20,884,395) with
  input selector **`0x8d80ff0a` = `multiSend(bytes)`**.
- OBSERVED: the same three EOAs (`0xaf7c`, `0xa216`, `0x1d68`) plus `0xcd6f959660eef9873c14f84d4b6893beb0ab8ef5`
  and `0x7e8d6204022f77a75fe49498e5dc083d5f22ad2f` are exactly the five accounts added as
  `AmmAppointedToRebalance` for USDC/USDT/DAI at 18,307,370–384; `0xf2c6…6694` is the **deployer** (12 contract
  creations, first sender of every `Initialized`, sender of the initial `OwnershipTransferred` at 15.346M / 18.307M).
- INFERRED: the operator layer is *EOA signers → Gnosis Safe `0xf6a9` → governance-owner contract `0xD92E` → proxies*,
  with `0xD92E` also accepting direct EOA calls from the same operator set (47 txs). **No privileged event in the
  scope's entire history was produced by an address outside this operator set.**
- **Correction to M-009 wording (OBSERVED):** "single owner 0xD92E…" is right, but the owner is a *contract*, not a
  key; "only the owner key remains" must read "only the operator/owner multisig path remains". Both remain out of
  program scope (out-of-scope governance infrastructure).

## 5. Upgrade lineage reproduces current implementation slots 8/8 (M-191b)

For every proxy, the **last `Upgraded` event's** implementation (decoded from `topics[1]`; OZ declares it `indexed`)
equals the EIP-1967 implementation slot read at head:

| proxy | last logged impl (block) | slot @ head | match |
|---|---|---|---|
| Router 0x16d1…26fd | 0xcc735caf…61d6 (23,876,361) | 0xcc735caf…61d6 | ✅ |
| Treasury USDC 0x1370…7Dc9 | 0x866d6c95…eb49 (20,884,395) | 0x866d6c95…eb49 | ✅ |
| Treasury USDT 0x28BC…b687 | 0xabcb3ad4…a82b (20,884,395) | 0xabcb3ad4…a82b | ✅ |
| Storage USDC 0xB3d1…4ba5 | 0x91c35e8e…f6ab1 (20,884,395) | 0x91c35e8e…f6ab1 | ✅ |
| Storage USDT 0x364f…B1CE | 0x622827f7…3f2e (20,884,395) | 0x622827f7…3f2e | ✅ |
| Treasury ETH 0x6339…eE4E | 0x30ae182c…153c (23,876,361) | 0x30ae182c…153c | ✅ |
| Treasury weETH 0xcC2f…4196 | 0xb1c0ccb1…f0c0 (23,876,361) | 0xb1c0ccb1…f0c0 | ✅ |
| Storage weETH 0x77Fe…e3b5 | 0x4f4f1613…ef8c (19,339,057) | 0x4f4f1613…ef8c | ✅ |

⇒ 45 `Upgraded` events, 8 proxies, 35 upgrade txs, **all sent by the operator set above**, and the terminal entry of
each lineage is the implementation currently live (matches S29's keccak baseline). No event-less code change and no
foreign upgrade ever occurred. Upgrade count per proxy: USDT treasury **14**, router **9**, USDC treasury **8**,
both storages **4+4**, ETH treasury **3**, weETH treasury **2**, weETH storage **1**.

## 6. Governance parameter history, decoded (M-192) — `params-history.txt`

`AmmPoolsParamsChanged(address indexed asset, uint32 maxLiquidityPoolBalance, uint32 autoRebalanceThreshold,
uint16 ammTreasuryAndAssetManagementRatio)` (declaration read from the public repo, hash verified):

| block | asset | maxLiquidityPoolBalance | autoRebalanceThreshold | ratio |
|---|---|---|---|---|
| 18,307,313/14/15 | USDT / USDC / DAI | 500,000,000 | 50 | 500 |
| 18,307,316 | stETH | 6,500 | 0 | 0 |
| 18,812,221 | stETH | **4,294,967,295** | 0 | 0 |
| 19,342,624 | weETH | 4,294,967,295 | 0 | 0 |
| 21,314,949 | USDT / USDC / DAI | 500,000,000 | 0 | 500 |
| 21,315,495 | USDT / USDC / DAI | 500,000,000 | 50 | 500 |
| 23,876,361 | stETH | 4,294,967,295 | **1** | 500 |
| 24,598,196 | **stETH (last governance action in scope)** | 4,294,967,295 | **1** | **10** |

Cross-checks against previously *measured* (lens/service-read) values:

- USDC/USDT `maxLiquidityPoolBalance = 500,000,000` ⇒ `cfgMax = 5e26` wad — **independently confirms S21/M-058's
  `cfgMax` behind the measured `IPOR_304` ceiling (499,908,642.03 USDC)** from the governance log rather than the lens.
- stETH `maxLiquidityPoolBalance = 4,294,967,295` (uint32 max) — **confirms M-015's "deposit cap is uint32 max"**.
- stETH `autoRebalanceThreshold = 1`, `ratio = 10` — **confirms M-016's lens reading (threshold 1, ratio 10)** and
  dates the change to block **24,598,196** (so the parameter has been stable for ~200k blocks, not "just changed").
- `AmmSwapsLiquidatorChanged` = `0x907ae230e3e6c15831ab52db1abb684bd2b5c49f` for USDT/USDC/DAI (18.307M) and stETH
  (18.812M, re-affirmed 23.876M); `AmmAppointedToRebalanceChanged` = the five operator EOAs of §4.

## 7. What this does NOT close (labelled)

- **UNKNOWN:** the name of event `0x8534de2e…` (172 stETH opens). Functionally attributed, not named.
- **UNKNOWN / queued:** stETH swap open↔close arithmetic — 172 stETH opens (unknown class) vs 384 `CloseSwap(6-arg)`
  on the router and 219 `RedeemStEth`. A per-tx pairing (open tx → close tx by collateral/trader) is needed before any
  claim about "every stETH swap was closed exactly once". Prior ticks proved the *accounting* identity
  (M-174/M-175/M-182), not the *per-position* pairing.
- **HYPOTHESIS (unchanged, blocked):** profitable rate *depression* via openSwap→mint→closeSwap→redeem still requires
  an EIP-712 risk order from the off-chain signer (M-009/M-023/M-024).
- The authority path `0xD92E` (contract) is out of program scope; its internals were not audited and are not claimed.

## 8. Verdict

**S28 verdict unchanged: no payable candidate.** This tick closes nothing new as *payable* and opens nothing
attacker-reachable, but it converts three standing assumptions into measurements:

1. the scope's complete event vocabulary and per-class counts are now enumerated from chain data (26 classes, 19,801
   logs, 0 gaps), not inferred from source;
2. the full privileged history (45 upgrades, 24 ownership events, 17 parameter changes, 14 pauses) is attributed to one
   operator path, and every upgrade lineage ends at the implementation that is live today (8/8);
3. the governance parameters behind the `IPOR_304` cap and the stETH rebalance ratio are confirmed from the logs that
   set them.

New method facts worth keeping: the 12-address filter is lossless (verified against four independent ledgers, 0
differing windows); one stalled batch can be finished by a resume run with a smaller batch (10); `Upgraded(address)`'s
implementation is in `topics[1]`, not in `data`.

## 9. Raw artefacts

```
findings/snapshots/scope-census-20261227T0421Z/
  topics.json            33 verified event signatures (Sourcify + 4byte + repo, all keccak-checked)
  census.jsonl           1,172 windows, 19,801 logs (address/topic0/block/tx per log)
  summary-final.txt      per-address and per-(address,event) table
  event-classes.txt      aggregate by class
  key-rows.txt           per-proxy counts for the operation events
  attribution.txt        privileged-op attribution + sender→target table + upgrade lineage vs slot
  params-history.txt     decoded AmmPoolsParamsChanged / Liquidator / AppointedToRebalance history
  census.log, census2.log
findings/harness/scope-full-life-event-census.py
findings/harness/topic-resolve-4byte.py
findings/harness/privileged-event-attribution.py
```
