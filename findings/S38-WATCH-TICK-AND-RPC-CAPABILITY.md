# S38 — STANDING WATCH TICK (GREEN) + RPC HISTORICAL-CAPABILITY RE-MEASURE

Tick 2026-12-26T03:20Z. Stage `post_window_readonly` (grant `G-5c3e21e6a836` expired
2026-12-25T04:45Z). This tick is **read-only**: `eth_call` / `eth_getStorageAt` / `eth_getCode` /
`eth_getLogs` against public mainnet RPCs. No transaction, no fork, no gate operation, no wrapper.
Pins **26,711,721 … 26,711,736** (`https://ethereum-rpc.publicnode.com` unless stated).

Two units of measurement, both bounded:
1. the whole standing recipe (the seven falsification triggers) at one pin;
2. a **capability** measurement that re-tests the standing `BLOCKED` item M-008
   ("event reconstruction needs an archive RPC") — the only blocker in S28 §5 that was
   never re-measured after the environment changed.

Harness (new): `findings/harness/rpc-history-capability.py`.
Raw: `findings/snapshots/20261226T0305Z/`

| file | probe |
|---|---|
| `upgrade-watch-pin.txt` | `upgrade-watch-pin.py` (8 proxy slots, 4 ipToken keccaks, four-pool pin, stETH exit wall) |
| `wiring-watch-pin.txt` | `wiring-watch-pin.py` (18 config pointers, AssetServices, governance config, 19 executed-code identities) |
| `full-pause-census.txt` | `full-pause-census.py` (76 selectors × 2 read paths) |
| `freeze-margin-mechanism-probe.txt` | `freeze-margin-mechanism-probe.py` (9 slots, buckets, freeze proof, writer gates) |
| `stake-flow-privilege.txt` | `stake-flow-privilege-probe.py` (allowance blast radius, routing liveness, `PT_706`/`PT_721`/`PT_722`) |
| `slot9-and-router-code.txt` | 9th EIP-1967 slot + router impl `bytes`/`keccak` |
| `rpc-history-capability.txt` | **new** `rpc-history-capability.py` (5 endpoints × {archive state, getLogs ladder}) |
| `rpc-window-boundaries.txt` | window boundary bisection (publicnode 10k/11k, drpc 100/101) + archive depth |
| `rpc-archive-depth.txt` | `eth_getCode` control + USDC `totalSupply()` at 20M/15M/10M/5M/1M |

> **VERDICT — OBSERVED:** every standing trigger is still NO; **S28 stands, no payable candidate.**
> The capability test produced one durable correction: **drpc.org serves historical *state* at least
> 16.7 M blocks deep, exact-match verified**, and publicnode serves `eth_getLogs` in **10,000-block**
> windows. M-008 is therefore no longer an absolute blocker — event reconstruction is now a
> chunked job (72 requests for 711 k blocks), not an impossibility.

---

## 1. M-130 — OBSERVED: trigger scoreboard (i)–(vii) all NO at blocks 26,711,721–26,711,736

| # | trigger | measurement this tick | verdict |
|---|---|---|---|
| (i) | impl slot change | 9/9 SAME (stETH `AmmStorage` `0x08a8Ec03…97c6` → `0x95257efe3ab9d36969d0014553eafcdca594a281`; router → `0xcc735caf…61d6`) | **NO** |
| (ii) | ipToken code change | 4/4 keccaks identical to S30: ipUSDC `0xd0b52fed…5d6cfb` (4412 B), ipUSDT `0x3d745ef0…beaa3db` (4412 B), ipweETH `0x4c10088b…7bd9098` (5577 B), ipstETH `0x882e759c…794b0f9a` (4027 B) | **NO** |
| (iii) | writer loses `onlyRouter` | `updateStorageWhenTransferToTreasuryInternal` / `…ToCharlieTreasuryInternal` → `0x83849d95` + `IPOR_008`; `LiquidityMining.addLpTokensInternal` → `PT_722` | **NO** |
| (iv) | `openSwap*` unpaused | 76-entry census: 76/76 `AGREE`, **24 paused / 52 not**, 0 mismatch — the 24 are exactly the tenors of all four assets | **NO** |
| (v) | `maxWithdraw < convertToAssets` | stETH gap 0 (`31,392,667,081,314,762,066` = `31,392,667,081,314,762,066`); weETH AM empty (0/0) | **NO** |
| (vi) | wiring re-point | `getConfiguration()` **18/18 SAME**, `AssetServices` **12/12 SAME**, `getAmmGovernancePoolConfiguration` **36/36 SAME**; 19 executed targets keep the S36 byte counts (ammPoolsService 21,056 B, stETH.pools 21,339 B, weETH.pools 23,380 B, stETH.openSwap 16,766 B, stETH.closeSwap 24,521 B, ammGovernanceService 12,531 B, stakeService 6,471 B, flowService 4,252 B …) | **NO** |
| (vii) | new routed frame able to choose `from` | stake/flow liveness re-measured: 11/12 selectors reach the service (`Address: low-level delegate call failed` wrapper) and the accounting gate holds — `unstakeLpTokensFromLiquidityMining(0xdEaD,[ipUSDC],[1])` → `PT_706`, `stakeLpTokensToLiquidityMining(addr,[],[])` / `claimRewardsFromLiquidityMining([])` → `PT_721` | **NO** |

Router code identity: impl **20,089 B**, keccak `0x8e260cd5a0cc0663f69f512c7c077d4f11054bb6bf9fec38334bd7eb7a4c85ce` — identical to the S36 baseline.

Freeze mechanism still reproduces on deployed bytecode (call-scoped `stateDiff` override, no fork):
baseline stETH LP `30,346,520,421,426,792,777` (30.346520 stETH = **96.5887 %** of float+`maxWithdraw`);
`collatPF = lhs+1` → `SafeCast: value must be positive`, visible from the treasury **and** through
`router.getIpTokenExchangeRate(stETH)`; boundary `collatPF = lhs-rhs` → LP `0`; mapping layout
re-confirmed by sentinel (slots 202/203). weETH margin `486,320,372,188,819,783` = **100 %**.
Four-pool drift: stETH LP moved `30,346,527,767,934,867,145` (S36) → `30,346,520,528,936,667,043` (this tick) over
the tick, consistent with the M-034 vault fee (~3.55e10 wei/block), no discontinuity.

Not re-run this tick: the router-residue probe (`weeth-service-closure-pin.py`). Last measured
S36/M-124: ETH 0 / stETH 1 wei / weETH 0 / WETH 0 / eETH 1 wei / claim 1 wei.

## 2. M-131 — OBSERVED: the five endpoints are on the same chain

`eth_getBlockByNumber(26,000,000)` returns the *same* header on publicnode, drpc, 1rpc and flashbots:
`hash 0xaca0179ffd1fa446ca3703890fd201c74ea033856481074663977acd7c69380e`, `timestamp 1789681763`.
All later cross-endpoint comparisons are therefore comparable.

## 3. M-132 — OBSERVED (new capability): drpc.org serves **archive state**, exact-match verified

The only sound test of "archive" is a value that was **recorded live at that same block** and has
since changed. Reference: `state.facts.pin_26705170` recorded
`AmmTreasuryEth.getLiquidityPoolBalance() @26,705,170 = 30,334,758,446,188,595,069` (OBSERVED then).
This tick the live value at 26,711,721 is `30,346,520,421,426,792,777` (OBSERVED) — i.e. the two
differ, so a node that serves *latest* for an old block is detectable.

```
https://eth.drpc.org
  getLiquidityPoolBalance @26705170 = 30334758446188595069   [ARCHIVE-EXACT]
  getLiquidityPoolBalance @26000000 = 31773703525913672009   [differs from live]
  getLiquidityPoolBalance @20000000 = 450193144997109003575  [differs from live]
https://1rpc.io/eth
  getLiquidityPoolBalance @26705170 = 30334758446188595069   [ARCHIVE-EXACT]
  getLiquidityPoolBalance @26000000 -> -32000 'historical state 95a4967a…19bf is not available'
https://ethereum-rpc.publicnode.com
  getLiquidityPoolBalance @26705170 -> HTTP 403 -32602 'Archive requests require a personal token'
```

**Method rule (binding):** "a node answered an old-block `eth_call`" proves nothing — any node can
answer with current state. Archive is proven only by an *exact match to a value you recorded live at
that block*, or by two different values at two old blocks plus a code check (§5).

## 4. M-133 — OBSERVED: the free-tier capability matrix (exact error strings)

| endpoint | historical `eth_call` | `eth_getLogs` window | evidence |
|---|---|---|---|
| `ethereum-rpc.publicnode.com` | **none** — 403 `-32602` "Archive requests require a personal token" at any old block | **10,000 blocks** (10,000 OK; **11,000 → 403 archive-token**) — requires an `address` filter (`-32701` otherwise) | `rpc-window-boundaries.txt` |
| `eth.drpc.org` | **≥ 10,000,000 blocks deep** (exact match @26,705,170) | **100 blocks** (100 OK, **101 → 400 code 35** "ranges over 100 blocks are not supported on free plan") | idem |
| `1rpc.io/eth` | ~6,500 blocks (26,705,170 OK; 26,000,000 → "historical state … is not available"); aggressive 429s | **50 blocks** (`-32602` "eth_getLogs is limited to 0 - 50 blocks range") | idem |
| `rpc.flashbots.net` | **none** — 403 `-32601` "rpc method is not whitelisted" for `eth_call` | **2,000 blocks** (`-32602` "block range greater than 2000 max") | idem |
| `eth.llamarpc.com` | — | — | HTTP **525** (TLS handshake failed) both runs |

## 5. M-134 — OBSERVED + INFERRED: `eth_call` returning `0x` at an old block means "no code", not "no state"

`getLiquidityPoolBalance` at 15,000,000 / 10,000,000 / 5,000,000 returned **`0x`** on drpc, which looks
like "archive ends here". It does not: `eth_getCode` at those blocks gives **0 bytes** for the stETH
treasury (deployed 2023-11-27) and **177 bytes** at 18,600,000 / 20,000,000 / 26,000,000.
Control with a pre-2020 contract on the same endpoint:

```
USDC.totalSupply @20000000 = 24,251,286,965.84
USDC.totalSupply @15000000 = 46,855,874,102.03
USDC.totalSupply @10000000 =   710,880,105.58
USDC.totalSupply  @5000000 = 0x   (USDC not deployed yet: code len 0)
USDC.totalSupply  @1000000 = 0x
```

**INFERRED:** drpc's archive is at least 16.7 M blocks deep (block 10 M, Aug 2020, answered with a
non-zero value); a missing-state node instead returns an explicit `-32000 historical state … is not
available` (measured on 1rpc), so the two failure modes are distinguishable by error class.

## 6. M-135 — CORRECTION to S28 §5 (the M-008 blocker statement)

Recorded in S28: *"free endpoints serve `eth_call` historical state only ~120 blocks back and
`eth_getLogs` only ~2,000 blocks / ~10,000 recent."* Measured now:
`eth_getLogs` 2,000 is the **flashbots** limit, not the general free-tier limit — **publicnode accepts
10,000 blocks**; and historical *state* is available 16.7 M blocks back on **drpc** (the "~120 blocks"
figure matches no endpoint measured today; the publicnode/1rpc numbers above are the current facts).
Consequence for the engagement: `s2d_reconstruct` (blocked since S2/M-008) is not impossible —
a 711 k-block sweep is **72 requests** on publicnode, plus arbitrary-precision state reads on drpc.

## 7. Method rules added this tick

1. **Archive must be proven by replay of a live-recorded value at the same block** (§3) — never by
   the mere success of an old-block call.
2. `eth_call → 0x` at an old block = **the address had no code**; confirm with `eth_getCode`, and
   distinguish from a missing-state node, which returns an explicit `historical state … not available`
   error (§5).
3. An HTTP **403 with a JSON-RPC body is a capability refusal, not a rate limit** — `urllib` throws
   `HTTPError` on any non-2xx and the diagnostic string is only in `e.read()`. Capture the body.
4. publicnode `eth_getLogs` requires an `address` filter (`-32701`), which is fine for this
   engagement: every query is scoped to one of the 11 in-scope addresses.
5. `eth_getLogs` free windows differ by an order of magnitude between endpoints — pick the endpoint
   per task (publicnode for breadth, drpc for depth of *state*).

## 8. STATUS & NEXT

No new surface, no payable candidate, **S28 stands**. Standing recipe remains five read-only probes
(`freeze-margin-mechanism-probe.py`, `upgrade-watch-pin.py`, `full-pause-census.py`,
`wiring-watch-pin.py`, `stake-flow-privilege-probe.py`) plus, for this tick only,
`rpc-history-capability.py`.

Queued next tick (falsifiable, now technically reachable): **s13_surplus_provenance** — reconstruct
the origin of the standing USDC/USDT surplus (**708.639481 / 898.585890**, unchanged since M-045) from
`Transfer` events on the two legacy treasuries, 26,700,000 → latest, in 10,000-block publicnode
windows (72 requests), and test the hypothesis "the surplus is donation/airdrop-derived, not an
accounting-artefact any caller can reproduce". Either outcome closes the last unexplained number in
the engagement.

Renewal remains operator-held (`findings/RENEWAL-REQUEST.md`); execution stays paused (post-window).
