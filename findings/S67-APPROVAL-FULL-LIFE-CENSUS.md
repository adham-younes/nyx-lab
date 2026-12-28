# S67 — Full-life Approval census WITH topics+data: the spender universe is 12, and no live allowance is pullable

Tick 2026-12-28T01:02Z–01:15Z · stage `post_window_readonly` · head pin **26,725,428** (`0x197cc2e`)
Read-only throughout: `eth_getLogs`, `eth_call`, `eth_getCode`, `eth_getStorageAt`, Sourcify source fetch.
**No fork, no transaction, no gate operation.** Grant `G-5c3e21e6a836` expired 2026-12-25T04:45Z
(renewal operator-held: `findings/RENEWAL-REQUEST.md`).

Unit of work: **s41_approval_full_life_census** — procedure rank (a), the brief's top item, unblocked by
M-208. It answers the question S59 could not (M-204: that census kept only `{a,t0,n_topics,blk,tx}`) and
closes M-206's stated limit — *"spender set is protocol-complete, not universe-complete"* — by enumerating
every spender ever approved on an in-scope token, then measuring which allowances are still live at head.

Harness: `findings/harness/approval-full-life-census.py` (new; `census|live|report`). Raw:
`findings/snapshots/approval-census-20261228T0104Z/{full.jsonl,live.json,census.log,head.txt}`.

```bash
# 1,139 windows of 10,000 blocks, 20 eth_getLogs per JSON-RPC POST, resumable
LOGS_RPC=https://rpc.mevblocker.io WINDOW=10000 \
  python3 findings/harness/approval-full-life-census.py census 15340000 26725428 \
    findings/snapshots/approval-census-20261228T0104Z/full.jsonl 20
python3 findings/harness/approval-full-life-census.py live   .../full.jsonl .../live.json
python3 findings/harness/approval-full-life-census.py report .../full.jsonl .../live.json
```

---

## 1. Completeness (OBSERVED)

```
windows_done=1162/1139   logs=1853   elapsed=158s   fails=0
```

- Range `[15,340,000 .. 26,725,428]` = the whole life of the four in-scope ipTokens, `address = the 4
  ipTokens`, `topics = [Approval]`, 10,000-block windows, **0 failed windows**.
- **Cross-check against S59 (independent run, different endpoint, different window size):** S59 counted
  **1,853** `Approval` logs with no topic filter; this census returns **1,853** `Approval` logs filtered by
  `topic0`. Exact agreement ⇒ the address filter is not dropping logs and the topic filter is not
  over-matching.
- Per token: **ipUSDC 777 · ipUSDT 575 · ipstETH 421 · ipweETH 80** = 1,853.
- Unique owners **846**, unique spenders **12**, unique `(owner,spender)` pairs **912**, unique
  `(token,owner,spender)` triples **1,064**. **Zero** approvals to the zero address.

## 2. The spender universe is 12 addresses, 2 of them protocol (OBSERVED)

Every Approval ever emitted on an in-scope ipToken, grouped by spender (log count / unique owners):

| spender | logs | owners | identification (Sourcify contract name) |
|---|---|---|---|
| `0xcc3fc4c9ba7f8b8aa433bc586d390a70560ff366` | 1,110 | 704 | **IPOR PowerToken (staking)** — UUPS proxy → impl `0x0a06ec40…5edc`, `LiquidityMiningEthereum`, `owner()=0xD92E9F03…D248` |
| `0x16d104009964e694761c0bf09d7be49b7e3c26fd` | 717 | 192 | **IporProtocolRouter** (in scope) |
| `0x000000000022d473030f116ddee9f6b43ac78ba3` | 7 | 3 | Permit2 |
| `0xc36442b4a4522e871399cd717abdd847ab11fe88` | 4 | 2 | NonfungiblePositionManager (UniV3) |
| `0x68b3465833fb72a70ecdf485e0e4c7bd8665fc45` | 3 | 2 | SwapRouter02 (UniV3) |
| `0x881d40237659c251811cec9c364ef91dc08d300c` | 3 | 2 | MetaSwap |
| `0xf75584ef6673ad213a685a1b58cc0330b8ea22cf` | 2 | 2 | EnsoRouter |
| `0x0000000000001ff3684f28c67538d4d072c22734` | 2 | 1 | AllowanceHolder |
| `0x111111125421ca6dc452d289314280a0f8842a65` | 2 | 1 | AggregationRouterV6 (1inch) |
| `0x6131b5fae19ea4f9d964eac0408e4408b66337b5` | 1 | 1 | MetaAggregationRouterV2 (Kyber) |
| `0xcab2fa2eeab7065b45cbcf6e3936dde2506b4f6c` | 1 | 1 | DSLOProtocol (name only; role UNKNOWN) |
| `0x1231deb6f5749ef6ce6943a275a1d3e7486f4eae` | 1 | 1 | LiFiDiamond |

**INFERRED:** the 10 non-protocol spenders are DEX/aggregator infrastructure; an allowance to them can only
be exercised by that contract, and only in the owner's own transaction. The only protocol-side spenders are
the PowerToken and the router.

## 3. 663 of 1,064 triples are still live at head (OBSERVED)

`eth_call allowance(owner,spender)` on each token at block 26,725,428 for every observed triple:

| spender | live / triples | of which MAX |
|---|---|---|
| PowerToken `0xcc3f…f366` | **624 / 810** | 603 |
| **router** `0x16d1…26fd` | **23 / 235** | 4 |
| Permit2 | 6 / 6 | 5 |
| SwapRouter02 | 2 / 2 | 2 |
| MetaSwap | 2 / 2 | 2 |
| EnsoRouter | 2 / 2 | 2 |
| UniV3 NFPM | 1 / 2 | 1 |
| Kyber MetaAggregationRouterV2 | 1 / 1 | 1 |
| DSLOProtocol | 1 / 1 | 1 |
| LiFiDiamond | 1 / 1 | 1 |
| 1inch AggregationRouterV6 | 0 / 2 | 0 |
| AllowanceHolder | 0 / 2 | 0 |

The router's 235 historical approvals are 419-exact/1-MAX for ipstETH, 93-exact/1-MAX for ipUSDT,
123-exact/1-MAX for ipUSDC, 78-exact/1-MAX for ipweETH (block range 18,333,744–23,790,458); 212 of them
have been consumed and read 0 today. The PowerToken's live MAX rows are the staking contract's own
`approve(router, MAX)` — see §5.

## 4. Falsification: no deployed path pulls an ipToken from a caller-supplied account (OBSERVED source)

The only way a third party can exercise a live ipToken allowance is a function that calls
`ipToken.transferFrom(from, …)` with `from` taken from calldata. Measured against the verified sources of
every bundle the in-scope router can delegatecall into:

| bundle (verified source, Sourcify) | ipToken `transferFrom` | redeem/pull mechanics |
|---|---|---|
| router impl `0xcc735caf…61d6` | **none** (no `transferFrom`, no `burn` at all) | dispatch only |
| stETH pools service `0xcd96ba89…ebbc` (`AmmPoolsServiceBaseV1.sol:132`) | none | `IIpToken(ipToken).burn(msg.sender, ipTokenAmount)` |
| weETH pools service `0x6966defb…a318` | none | same base class, burn `msg.sender` |
| legacy pools service `0x912AE5D9…f337` (`AmmPoolsService.sol:319`) | none | `IIpToken(poolCfg.ipToken).burn(msg.sender, ipTokenAmount)` |
| stETH open-swap service `0x0ccccdc5…b361` | none (no ipToken reference) | collateral pulls only |

Every `safeTransferFrom` in those bundles has `from = msg.sender`, or `ammTreasury` / `iporProtocolRouter`
for the internal leg:

```
steth/AmmPoolsServiceBaseV1.sol:96   safeTransferFrom(msg.sender, ammTreasury, assetAmount)
steth/AmmPoolsServiceBaseV1.sol:134  safeTransferFrom(ammTreasury, beneficiary, amountToRedeem)
steth/AmmPoolsServiceStEth.sol:86    safeTransferFrom(msg.sender, iporProtocolRouter, wEthAmount)
weeth/AmmPoolsServiceWeEth.sol:175   safeTransferFrom(eEthFrom, iporProtocolRouter, inputAssetAmount)
weeth/AmmPoolsServiceWeEth.sol:210   safeTransferFrom(weEthFrom, ammTreasury, weEthAmount)
legacy/AmmPoolsService.sol:238       safeTransferFrom(msg.sender, poolCfg.ammTreasury, assetAmount)
legacy/AmmPoolsService.sol:323       safeTransferFrom(poolCfg.ammTreasury, beneficiary, redeemAmount)
openswap/AmmOpenSwapServiceStEth.sol:234,236,243  safeTransferFrom(msg.sender, …)
```

`eEthFrom` / `weEthFrom` are the only variable `from` arguments. **OBSERVED — every entry point that reaches
them supplies a constant:**

```solidity
provideLiquidity(poolAsset, inputAsset, beneficiary, amount):
  weETH → _provideLiquidityWeEthToAmmPoolWeEth(beneficiary, amount, msg.sender)
  eETH  → _wrapEethToWeEth(amount, msg.sender)
  ETH   → _wrapEethToWeEth(eEthAmount, iporProtocolRouter)
  WETH  → _unwrapWethToEth(amount) → _wrapEethToWeEth(eEthAmount, iporProtocolRouter)
provideLiquidityWeEthToAmmPoolWeEth(beneficiary, amount):
  → _provideLiquidityWeEthToAmmPoolWeEth(beneficiary, amount, msg.sender)
```

No calldata value reaches a `from`. **INFERRED (M-210):** none of the 663 live allowances can be exercised
by anyone other than the owner or the approved spender acting for the owner. The approval class is closed
on the historical dimension as well as the live one.

## 5. The one protocol-side allowance that matters, and why it is inert (OBSERVED + HYPOTHESIS)

The PowerToken (staking, **out of scope** — not one of the 12) holds user-staked ipTokens and has granted
the in-scope router `type(uint256).max` on all four:

| token | `allowance(PowerToken, router)` | `balanceOf(PowerToken)` | `balanceOf(router)` |
|---|---|---|---|
| ipUSDC | MAX | 19,166.415656429285409245 | 0 |
| ipUSDT | MAX | 10,508.648389871750421495 | 0 |
| ipstETH | MAX | 3.127212933596017287 | 0 |
| ipweETH | MAX | 0.428487025493547586 | 0 |

Grant path: `LiquidityMiningEthereum.sol:5269 grantAllowanceForRouter(address)` → `approve(routerAddress,
type(uint256).max)`, **`onlyOwner`**. It is inert today because §4 found no router-reachable
`ipToken.transferFrom`. 

**HYPOTHESIS (latent, not a finding):** a future router/pools-service upgrade that added an
`ipToken.transferFrom(from, …)` with a caller-supplied `from` would turn this MAX allowance into a theft
path against staked funds. Upgrades are owner-gated (M-009), the program's framing is "initial attack
only", and no such function exists in the deployed bytecode — so this is a watch item, not a reportable
vulnerability.

## 6. Effect on the ledger (INFERRED)

- **M-206 limit closed.** S65/M-206 said the live allowance matrix was "protocol-complete, not
  universe-complete". The universe is now measured: **12 spenders in the whole history**, 2 protocol
  (router, PowerToken), 10 external routers. No unknown protocol-side spender exists.
- **S28 verdict unchanged: no payable candidate.** Nothing new is reachable; the 663 live rows are
  owner-authorised and pullable only by their spender.
- **M-204 is remediated for this class.** The full-life Approval records now persist
  `topics[0..2] + data + logIndex + block + tx`, and the artifact is reproducible from a clean state with
  the commands in the header.

## 7. Infrastructure correction (OBSERVED — supersedes M-208 routing for deep logs)

M-204b recorded `rpc.mevblocker.io` as 403 on deep `eth_getLogs`; M-208 routed deep logs to
`gateway.tenderly.co` at a 1,500-block cap with intermittent 429. Re-measured this tick:

| endpoint | deep `eth_getLogs` | max range | batch of 20 |
|---|---|---|---|
| `rpc.mevblocker.io` | **200** | 10,000 blocks (`-32602` above) | **20/20 OK, 0.32 s, 0 errors** |
| `gateway.tenderly.co/public/mainnet` | 200 | 1,500 blocks | 429 under sustained load |
| `eth.merkle.io` | 429 | — | — |
| `eth.drpc.org` | 400 (`ranges over 100 blocks`) | 100 | — |
| `1rpc.io/eth` | 200 + `-32602` (`limited to 0-50 blocks`) | 50 | — |

1,139 ten-thousand-block windows in **158 s, 0 failed windows**. **Binding for later ticks: deep
`eth_getLogs` → `rpc.mevblocker.io`, 10,000-block windows, 20 per POST; head `eth_call` →
`ethereum-rpc.publicnode.com`.** The M-208 1,500-block/Tenderly route stays as fallback only.

## 8. Next (unchanged priority order)

1. Re-run the full-life **Transfer** census with full topics on the four ipTokens (same harness pattern) —
   the only remaining S59 artifact that lost its payloads; it would let every historical LP mint/burn/transfer
   be paired with its owner, closing the last "who" gap in the ledger.
2. Standing watch at a fresh pin (six probes, `upgrade-watch-pin.py` etc.) — routine, low value now.
3. Do **not** re-open: the approval matrix (M-205), the approval class (M-206, closed again here), the
   rebase-vs-flow question (M-207), the ipToken ledgers, the freeze class, the rounding book, the
   swap-position ledger, or the standing watch itself.
