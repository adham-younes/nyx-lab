# S55 — M-008 unblocked: keyless ARCHIVE getLogs found; 14-day in-scope activity + treasury outflow census

**Stage** `post_window_readonly` (grant `G-5c3e21e6a836` documented expiry 2026-12-25T04:45Z elapsed;
execution on gate-bound targets not authorised). **No fork, no transaction, no gate operation, no wrapper.**
**Tick** 2026-12-27T02:40–03:05Z. **Head at start** `26,718,756` → `26,718,794` (mid-tick).
**RPC** `https://rpc.mevblocker.io` (NEW: archive-capable, keyless) — discovery + controls below.
**Raw** `findings/snapshots/archive-20261227T0250Z/` (`census-100k.txt`, `tx-465b85e7.txt`,
`flow-steth-OUT-50k.txt`, `flow-100k.txt` [incomplete]).

Exact commands (all read-only, `eth_getLogs` / `eth_getTransactionReceipt` only):

```bash
python3 findings/harness/archive-activity-census.py 26718766 100000
# tx decode: eth_getTransactionByHash/Receipt 0x465b85e7dbd74af1c43b713e11dad7c26cac4bb144fb59bd2f11e6d63fc751cb
# stETH treasury outflow scan: address=stETH, topics=[Transfer, treasury], 5 windows x 10k, blocks 26,668,794..26,718,794
```

> **VERDICT — no finding.** This tick's value is a **new data path** (M-179) that closes the long-standing
> M-008 "no archive RPC" blocker for log censuses, and two read-only measurements built on it (M-180, M-181).
> S28's verdict stands: no payable candidate. The pools are protocol-inert over 14 days; the only in-scope
> logs are plain ERC-20 ipToken transfers inside an out-of-scope Balancer V3 router transaction.

---

## 1. M-179 (OBSERVED) — `rpc.mevblocker.io` serves ARCHIVE `eth_getLogs`; every prior endpoint did not

Prior ticks recorded "event reconstruction BLOCKED, needs archive RPC" (M-008, S28 §5) and, later, that
publicnode caps `getLogs` at the last ~5,000 blocks / 10 addresses (S54 method trap). Both are now superseded
for **log census** purposes by a single keyless endpoint.

Discovery control (single filter, `address=USDC`, `topics=[Transfer]`), all proven with a *positive* result far
behind head — an empty answer alone would not prove archive depth:

| endpoint | depth probe | result |
|---|---|---|
| `rpc.mevblocker.io` | USDC transfers @ `head-75,000`, 1,000-blk window | **`query returned more than 10000 results`** ⇒ real deep data |
| `rpc.mevblocker.io` | USDC transfers @ `head-500,000 / -1,000,000 / -2,000,000`, 200-blk | overflow (>10,000) at **all three** ⇒ archive ≥ 2.0 M blocks |
| `rpc.mevblocker.io` | router `0x16d1…26fd` any-topic @ `head-2,000,000` 10,000-blk | **`logs=2`** (genuine deep in-scope hit) |
| `eth.llamarpc.com` | same | HTTP 525 |
| `rpc.flashbots.net`, `eth.merkle.io`, `eth.drpc.org`, `eth-mainnet.public.blastapi.io` | same | HTTP 400 |
| `1rpc.io/eth` | same | `eth_getLogs limited to 0-50 blocks` |
| `virginia.rpc.blxrbdn.com` | same | `method not available` |
| `mainnet.gateway.tenderly.co` | same | `maximum 1500 blocks without an access key` |
| `api.zan.top/eth-mainnet` | same | unavailable for unregistered accounts |
| `eth.blockrazor.xyz` | same | `log query range must not exceed 25 blocks` |
| `rpc.eth.gateway.fm` | same | HTTP 402 |
| `eth.blockscout.com/api/v2/tokens/…` | token info | HTTP 403 |

**OBSERVED — endpoint limits of `rpc.mevblocker.io`:** block range ≤ **10,000**; a query returning **>10,000
results** errors `-32005 query returned more than 10000 results, Try with this block range [..]` (useful — the
error carries the max admissible sub-range); it does **not** impose the 10-address cap publicnode has (a
12-address `address` filter returned results). Depth demonstrated to at least **2,000,000 blocks**.

**INFERRED — this unblocks M-008 for *activity/flow censuses* only.** It does not restore pre-16.7h
*state* (`eth_call` at arbitrary historical pins) on the free tier and does not restore `eth_getStorageAt`
archive reads except through this endpoint's own historical state (untested beyond logs this tick).

## 2. M-180 (OBSERVED) — 14-day in-scope activity census: 4 logs, all one out-of-scope Balancer tx

Harness `findings/harness/archive-activity-census.py` (new). Filter = the **12 in-scope addresses**, any topic,
blocks `26,618,766..26,718,766` (100,000 blk ≈ **14 days** — 6× the S54 16.7 h reach).

```
POSITIVE-CONTROL USDC transfers [26,718,666, 26,718,766]: logs=5163      # sensor proven live
WINDOW 26,618,766..26,628,765 logs=4                                    # the only hit of the whole census
WINDOW (all other 9 windows)                  logs=0
TOTAL in-scope logs [26,618,766, 26,718,766] = 4
```

All 4 hits are in **one transaction** `0x465b85e7dbd74af1c43b713e11dad7c26cac4bb144fb59bd2f11e6d63fc751cb`
@ block `26,625,218`, topic0 = ERC-20 `Transfer`, one log per **ipToken**:

| token | from | to | value |
|---|---|---|---|
| ipUSDC `0x7c0e…1a88` | `0x000000000004444c5dc75cb358380d2e3de08a90` | `0x3d403fae32108a5086bf91c3b680f232a688709d` | `28.375725634717047390` |
| ipUSDT `0x9Bd2…edC6` | `0x000000000004444c…08A90` | `0x3d403fae…709d` | `0.003487908713077724` |
| ipstETH `0xc404…1F0c` | `0x000000000004444c…08A90` | `0x3d403fae…709d` | `0.000004874314217664` |
| ipweETH `0xaC5B…6125` | `0x000000000004444c…08A90` | `0x3d403fae…709d` | `0.000003249299115696` |

Tx shape (OBSERVED `eth_getTransactionReceipt`): `tx.to = 0xbd216513d74c8cf14cf4747e6aaa6420ff64ee9e`,
selector `0xdd46508f`, **141 logs**, and the transfer origin `0x000000000004444c5dc75cb358380d2e3de08a90`
is the address the engagement already used as an **independent third-party holder** in S3 (the weETH LP
round-trip). The 141-log batch pays out a mixed basket (aUSDC, stkAAVE/Aave, stETH, USDT, wstETH, …).

**INFERRED:** this is a **Balancer V3 router batch** (`0x0000…4444c…08A90` = Balancer V3 Router; its vault
`0xba1333…9ba9` is also in the logs) executing a **proportional exit from a third-party pool that holds
ipTokens**, paying the EOA `0x3d403fae…709d` its pro-rata share of all four ipTokens. These are **plain ERC-20
transfers on the ipToken contracts** — i.e. secondary-market token movement — **not a call to any in-scope
IPOR function** (no router selector, no provide/redeem, no mint/burn). The ipTokens are held by a third-party
Balancer pool, not by protocol custody.

**OBSERVED — conclusion:** over 14 days **no IPOR protocol function was invoked on any of the 12 in-scope
addresses**; the only events are third-party secondary transfers of the immutable ipTokens. This extends
dimension (xi) (S54/M-177 "inert over 16.7 h") to **14 days** with the same verdict. No finding.

## 3. M-181 (OBSERVED) — stETH treasury float untouched for 7 days

Filter `address = stETH 0xae7ab9…7fE84`, `topics = [Transfer, treasury 0x63395EDA…eE4E]` (outflow only), blocks
`26,668,794..26,718,794` (50,000 blk ≈ 7 days), 5 × 10,000 + tail:

```
win 26,668,794..26,677,793 n=0
win 26,677,794..26,687,793 n=0
win 26,687,794..26,697,793 n=0
win 26,697,794..26,707,793 n=0
win 26,707,794..26,717,793 n=0
win 26,718,794..26,718,794 n=0
stETH OUT-of-treasury 50k blk: 0 errors 0
```

**OBSERVED:** zero stETH left the stETH **treasury** in 7 days (no errors). Consistent with M-177's 16.7 h
flow census (the single 0.000821 stETH outflow there was from the **AM vault** `0xb8a4…715e`, not the treasury
`0x6339…eE4E`) and with M-174's `float delta = 0`. The treasury float (`2.2506…` stETH) is not being drained.
No finding.

## 4. METHOD TRAPS (NEW, binding)

- **`rpc.mevblocker.io` is the first keyless ARCHIVE `getLogs` endpoint found** (depth ≥ 2.0 M blocks,
  10,000-block range, 10,000-result cap). Its >10,000-result error message carries the admissible max
  sub-range — read it, don't guess.
- **Topic-filtered scans of a *busy* token (stETH) time out server-side** on this free tier even at 10,000
  blocks — 3/10 windows timed out at 20 s and 2/5 at 55 s in the aborted `flow-100k` attempt; raising the
  timeout to 55 s let the *single-address OUT* scan complete cleanly. Practical rule: census **quiet
  emitters** (the 12 in-scope addresses) freely; **busy-token flow censuses** must be one direction × one
  holder at a time with a ≥55 s per-call timeout, and even then expect intermittent timeouts.
- `eth.blockscout.com/api/v2/*` returns **HTTP 403** from this sandbox (do not retry as if rate-limited).
- (reconfirmed) publicnode 10-address `getLogs` cap and ~5,000-block depth still apply on that endpoint.

## 5. STATUS

- Stage `post_window_readonly`; this tick read-only throughout. No transaction broadcast, no gate op, no wrapper.
- **S28 VERDICT UNCHANGED:** no payable candidate. The archive path opens historical/flow censuses, not new
  state; nothing measured here contradicts the four-pool solvency or the accounting identities (M-158/M-171/
  M-174/M-175).
- **Next:** (a) use M-179 to run an ipToken **mint/burn ledger reconciliation** (Σmint − Σburn == totalSupply)
  over a token's full life — the definitive test of the mint/burn accounting class, previously impossible
  without archive logs; (b) keep the standing watch; (c) do NOT re-derive M-174/175/177/178 or the v1 balance
  sheet; renewal is operator-held (`findings/RENEWAL-REQUEST.md`).
