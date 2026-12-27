# S60 — Scope-wide swap-position ledger + the S59 UNKNOWN event named (M-193..M-195)

Tick: 2026-12-27T05:10Z–06:05Z · stage `post_window_readonly` · head pin **26,719,356** (measured)
Read-only throughout: `eth_blockNumber`, `eth_getLogs`, `eth_getTransactionByHash`, `eth_call` (Sourcify ABI reads
are off-chain). **No fork, no transaction, no gate operation, no wrapper.**

Work item `s34_swap_position_ledger`. Brief (0b) asked for the one measurement the engagement never made: the
accounting identity was closed (M-174/175/182) but no tick had ever checked whether each opened position is **closed
exactly once**. Brief (0) — the last UNKNOWN event class — was closed in the same run because the same fetch carries
the payload.

---

## 0. Method (OBSERVED)

New harness `findings/harness/steth-swap-position-pairing.py` (read-only; three modes `fetch` / `ledger`).

```
D=findings/snapshots/steth-pairing-20261227T0500Z
python3 findings/harness/steth-swap-position-pairing.py fetch 18300000 26719356 $D/router-logs.jsonl 20
python3 findings/harness/steth-swap-position-pairing.py fetch 15300000 26719356 $D/treasury-opens.jsonl  20 \
        0x137000352B4ed784e8fa8815d225c713AB2e7Dc9,0x28BC58e600eF718B9E97d294098abecb8c96b687 \
        0x29267df9e90ec6126925ee936b6dc88a7da741b06bcd364f02acf9d38a7b97f7
python3 findings/harness/steth-swap-position-pairing.py fetch 15300000 26719356 $D/treasury-closes.jsonl 20 \
        0x137000352B4ed784e8fa8815d225c713AB2e7Dc9,0x28BC58e600eF718B9E97d294098abecb8c96b687 \
        0x419c5630beff01fc1dac4344c91200ab09a9c8883e550a75e31a391e4142dcc1
python3 findings/harness/steth-swap-position-pairing.py ledger $D/router-logs.jsonl \
        $D/treasury-opens.jsonl $D/treasury-closes.jsonl | tee $D/pairing-summary.txt
```

Full logs (topics + data) from the in-scope router `0x16d1…26fd` over its whole life (842 windows of 10,000 blocks,
`address`-only filter, **0 error windows, 2,224 logs**) plus the two in-scope legacy treasuries filtered on the open
and legacy-close topics (1,142 windows each, 0 errors). Position identity is the swapId in `topics[1]`; the pool is
read from the event payload (`asset` field in the 17-word BaseV1 open and both close variants; `inputAsset` in the
15-word legacy open, where the two coincide).

## 1. M-193 (OBSERVED) — the S59 "UNKNOWN" event is named, by hash

S59 left one event class unresolved: `0x8534de2e…21335beb`, 172 logs, router only. Its payload decodes as
2 addresses + 1 direction + an 8-word amount struct + 2 timestamps + a 4-word indicator = **17 data words**, which is
one word more than the legacy 15-word `OpenSwap`. Candidate canonical signature, hashed locally:

```
OpenSwap(uint256,address,address,address,uint8,
         (uint256,uint256,uint256,uint256,uint256,uint256,uint256,uint256),
         uint256,uint256,(uint256,uint256,uint256,uint256))
  -> keccak = 0x8534de2e250e111b80b34e6e91e687d99262e65a434f09c1433f9a9a21335beb   EXACT MATCH
```

Field-by-field validation on all 172 logs (`OBSERVED`):

| field | value | check |
|---|---|---|
| `inputAsset` (d0) | stETH 143 / `0xeeee…eeee` (ETH pseudo-address) 29 | both stETH entry paths present |
| `asset` (d1) | stETH, 172/172 | pool identity |
| `direction` (d2) | 0 → 91, 1 → 81 | both legs |
| `iporPublicationFee` (d9) | `5e15` (0.005) on 172/172 | flat oracle fee, as designed |
| `endTimestamp-openTimestamp` | 2,419,200 s ×140 · 5,184,000 s ×24 · 7,776,000 s ×8 | exactly 28 / 60 / 90 days |
| `collateral` (d5) vs `notional` (d6) | `collateral > 0` and `notional ≥ collateral` on 172/172 | leverage ≥ 1 |

So S59's honest gap is closed: **UNK = `OpenSwap` with an explicit `asset` field** (BaseV1 stETH variant), not an
unknown protocol action.

## 2. M-193b (OBSERVED) — the six deployed stETH open entry points, selectors verified

S23/S31 labelled `0xa9c659c3` as `openSwapPayFixed28daysStEth`. That label was re-verified from the **deployed**
service ABI rather than from repo HEAD: Sourcify v2 `?fields=abi` for the stETH open-swap service
`0x0ccccdc5b809c71ce5cd298907aad117513ab361`, every function selector recomputed locally with keyless keccak:

```
0xa9c659c3 openSwapPayFixed28daysStEth     (address,address,uint256,uint256,uint256,(8-word struct incl. bytes))
0xbf9645cc openSwapPayFixed60daysStEth
0x53ee8fa0 openSwapPayFixed90daysStEth
0xa8e36d85 openSwapReceiveFixed28daysStEth
0x6e407333 openSwapReceiveFixed60daysStEth
0xb82ebe87 openSwapReceiveFixed90daysStEth
```

all six match their keccak; the 5 distinct selectors sampled from the 172 emitting txs are exactly a subset of these
six, and the tenor histogram above matches the 28/60/90 split. Artifact:
`$D/steth-open-selectors.txt`.

Cross-check that also dates the gap: the **same** signature strings taken from repo HEAD (`RiskIndicatorsInputs` with
6 fields) hash to *different* selectors (`0xef0d2d10` etc.). The deployed struct has 8 members (last one `bytes`).
⇒ repo HEAD ≠ deployed era, independently of S1's bytecode argument. **Do not name deployed selectors from repo-HEAD
source strings.**

## 3. M-194 (OBSERVED) — every in-scope swap is closed exactly once

`pairing-summary.txt`, per asset, id = swapId:

| asset | opens | distinct | open id range | closes | distinct | close id range | open dups | close dups | closed-no-open | open-no-close |
|---|---|---|---|---|---|---|---|---|---|---|
| USDC | 1,378 | 1,378 | 1 – 1,378 | 1,378 | 1,378 | 1 – 1,378 | 0 | 0 | 0 | 0 |
| USDT | 463 | 463 | 1 – 463 | 463 | 463 | 1 – 463 | 0 | 0 | 0 | 0 |
| stETH | 172 | 172 | 1 – 172 | 172 | 172 | 1 – 172 | 0 | 0 | 0 | 0 |
| DAI | 37 | 37 | 324 – 360 | 40 | 40 | 321 – 360 | 0 | 0 | 3 (321,322,323) | 0 |
| **total** | **2,050** |  |  | **2,053** |  |  | **0** | **0** | **3** | **0** |

For USDC, USDT and stETH the id set is the **complete contiguous range 1..N** on both sides: every id was opened
exactly once and closed exactly once. **No double-close exists anywhere in the history of the 12 in-scope addresses**
— the strongest negative result of the engagement so far for this class. Totals also reconcile with M-190:
2,050 opens = 1,878 `OpenSwap`(15-word) + 172 `OpenSwap`(17-word); 2,053 closes = 1,669 legacy 7-arg + 384 BaseV1
6-arg.

## 4. M-195 (OBSERVED + INFERRED) — the 3 DAI close-only ids

The only asymmetry in the sweep. OBSERVED: ids 321, 322, 323 have a `CloseSwap` and no `OpenSwap` on any of the 12
in-scope addresses; the lowest DAI open id in scope is 324. INFERRED (not proven): DAI opens are emitted by the DAI
`AmmTreasury`, which is **not** one of the 12 in-scope addresses — the same emission split that is directly measured
for USDC/USDT, where 1,286 USDC opens and 385 USDT opens land on the treasury proxies and only 92 / 75 on the router.
Ids 1..323 for DAI were therefore opened outside the censused set, and their closes (321–323) are closes of positions
whose open log this engagement cannot see. No value claim is made from this; it is a scope artefact, not a finding.

## 5. Method traps (binding, new)

- (a) **Do not identify an event by its name.** Two different `topic0` both decode as `OpenSwap` (15-word legacy
  `(uint256,address,address,uint8,(7×uint256),uint256,uint256,(4×uint256))` and 17-word BaseV1 with `address asset`).
  Same name, different signature, different topic. Resolve the *signature*, then hash it.
- (b) **swapId counters are per-pool.** An id set intersect across assets is meaningless; an early pass this tick
  produced a spurious "UNK ids ⊂ close ids" because USDC ids 1..172 exist. Group by the event's `asset` field first.
- (c) **One id space, two emitting addresses.** Opens at the treasury, closes split between legacy 7-arg (treasury)
  and BaseV1 6-arg (router). A router-only census under-counts opens by 1,674 and reports ~180 phantom orphans.
- (d) mevblocker rejects `"address": "<json array as string>"` with `-32602 invalid address`; send a real JSON list.
  Same for any argument you serialise by hand.
- (e) `0xeeee…eeee` is IPOR's ETH pseudo-asset in event payloads — not a token, not an address to call.

## 6. Verdict

- Position layer CLOSED: no double-close, no unclosed position, no orphan inside scope (only the 3 DAI ids explained
  by an out-of-scope emitter).
- S59's last UNKNOWN event NAMED by keccak.
- **S28 verdict unchanged: no payable candidate.** Brief item (0b) is done; do not redo the four ipToken ledgers, the
  identity reconciliations, M-174/175/177/178/180..192, or this pairing.
