# S65 — APPROVAL SURFACE OF THE SCOPE: who can spend an in-scope contract's tokens?

Tick 2026-12-28T00:05Z–00:40Z · stage `post_window_readonly` · pin **26,725,120** (`0x197cb00`)
Read-only throughout: `eth_getLogs`, `eth_call`, `eth_blockNumber`, `eth_getCode`. **No fork, no transaction,
no gate operation, no wrapper.** Grant `G-5c3e21e6a836` expired 2026-12-25T04:45Z (operator-held renewal:
`findings/RENEWAL-REQUEST.md`).

Unit of work: **s39_approval_surface** — the one DeFi bug class in the S0 intel list that no tick had measured:
*token approval abuse*. S59/M-190 counted **1,853 `Approval` events** on 4 of the 12 in-scope addresses but never
asked who approved whom or whether any of it is still live. New harness:
`findings/harness/approval-surface-census.py` (`scan` | `offline` | `matrix` | `live`).

Raw: `findings/snapshots/approval-20261228T0010Z/{offline.txt,matrix.txt,allowance-matrix.json,approval-scan.jsonl}`.

```bash
python3 findings/harness/approval-surface-census.py scan   15340000 26725120 findings/snapshots/approval-20261228T0010Z/approval-scan.jsonl
python3 findings/harness/approval-surface-census.py offline findings/snapshots/approval-20261228T0010Z/approval-scan.jsonl findings/snapshots/approval-20261228T0010Z/approval-offline.json
RPC=https://ethereum-rpc.publicnode.com \
python3 findings/harness/approval-surface-census.py matrix 26725120 findings/snapshots/approval-20261228T0010Z/allowance-matrix.json
```

---

## 1. M-204 OBSERVED — the committed census cannot answer the question (and the re-scan is now blocked)

- **OBSERVED:** every log record in `findings/snapshots/scope-census-20261227T0421Z/census.jsonl` has exactly the
  keys `{a, blk, n_topics, t0, tx}` — 19,801/19,801 records. `topics[1..]` and `data` were **not persisted**, so
  owner, spender and amount of the 1,853 approvals are unrecoverable offline. (Cheap, binding lesson: a census that
  keeps only `topic0` answers "which classes", never "which parties".)
- **OBSERVED:** the full-life re-scan for `Approval(address,address,uint256)` =
  `0x8c5be1e5ebec7d5bd14f71427d1e84f3dd0314c0f7b2291e5b200ac8c7c3b925` (recomputed locally by keccak, not
  copied) over `[15,340,000, 26,725,120]` × 12 addresses failed **57/57 batches with HTTP 403** on
  `rpc.mevblocker.io`. See §5 — this is a capability **regression** since the 03:05Z/05:10Z ticks of 2026-12-27.

## 2. M-205 OBSERVED — live allowance matrix, `owner` = in-scope address

The question that matters for "approval abuse" is one-directional: **which spender can move an in-scope
contract's tokens?** That is `token.allowance(owner=in-scope, spender=X)`, and it is answerable at head with
`eth_call` alone. Spender set is **complete by construction** w.r.t. the protocol's own wiring:

| spender source | addresses |
|---|---|
| the 12 in-scope contracts | router, 3 treasuries, 3 storages, 4 ipTokens (11 distinct + router) |
| AM vault, read from the treasury (`ammAssetManagement()`) | stETH `0xb8a45110…715e`, weETH `0x087b4042…a860` |
| AM vault, read from the pools service (`getAmmPoolServiceConfiguration(asset)[5]`) | **USDC `0x43ee0243ea8cf02f7087d8b16c8d2007cc9c7ca2`**, **USDT `0xabab980f0ecb232d52f422c6b68d25c3d0c18e3e`**, DAI `0x20e934c725b6703f0ac696f1689008057db9ac44` (new addresses, OBSERVED this tick) |
| sanity | `0x000…000` |
| wrap/swap-only spenders, probed explicitly | weETH `0xCd5f…b7ee` (eETH wrap), Curve stETH/ETH pool `0xDC24…7022`, wstETH `0x7f39…2Ca0` |

Tokens: USDC, USDT, DAI, stETH, weETH, WETH, ipUSDC, ipUSDT, ipstETH, ipweETH (+eETH for the wrap pairs).
Balances were read first; the spender loop runs only for a non-zero holder.

**Result at pin 26,725,120 — exactly four non-zero allowances exist in the whole matrix:**

| token | owner | spender | allowance | owner balance |
|---|---|---|---|---|
| USDC | AmmTreasuryUsdc `0x1370…7Dc9` | router `0x16d1…26fd` | `MAX − 2,210,786,794` | 2,750,208,094 (2,750.208094) |
| USDT | AmmTreasuryUsdt `0x28BC…b687` | router | `MAX` = 2^256−1 | 751,222,950 (751.222950) |
| stETH | AmmTreasuryEth `0x6339…eE4E` | router | `MAX` | 25,626,723,819,231,581 (0.025626723819231581) |
| weETH | AmmTreasuryWeEth `0xcC2f…4196` | router | `MAX` | 486,320,372,188,819,783 (0.486320372188819783) |

Everything else in the matrix is **0**: no in-scope address approves any other in-scope address, neither AM vault,
the zero address, or any listed wrap/swap spender. No in-scope owner holds any ipToken (all four `balanceOf` = 0),
so the ipToken rows are structurally empty rather than untested.

The five explicit wrap/swap pairs are all **0 allowance** and report the router's residual balances:
eETH **1 wei**, stETH **1 wei**, WETH **0** (this extends S61/S64's stranded-value line: router holds 1 wei stETH
**and** 1 wei eETH; no WETH; nothing sweepable).

**INFERRED (arithmetic, not a claim of behaviour):** `MAX − 2,210,786,794` on USDC is the classic
"allowance that decrements on `transferFrom`" residual — i.e. `2,210.786794` USDC has been pulled out of the USDC
treasury by the router since the last `forceApprove(MAX)`, matching S12's static note. The other three read exactly
`MAX`, which is what a `forceApprove(MAX)` immediately preceding an operation that pulls nothing leaves behind.
Neither number is a finding: the spender is the in-scope router in all four rows.

## 3. M-206 — verdict on the class: CLOSED at head, not payable

- **OBSERVED:** the only live allowances an in-scope contract grants are the four `treasury → router` entries
  (MAX), plus zero-to-nothing everywhere else.
- **INFERRED:** a MAX allowance to the router is not itself a surface, because the only code that can call
  `transferFrom(treasury, …)` is the pools service running as a `delegatecall` **inside the router**, reached only
  through `provide*/redeem*/closeSwap*`; S24 (provide/redeem accounting) and S63/M-199 (`lp_debit == payout`) both
  measured that the pulled amount is credited to the caller of that function, never to an attacker-chosen address.
  The AM approvals are exact-amount and fully consumed (`allowance == 0` at head), which is why no row exists for
  either AM vault.
- **Static backstop (deployed-era sources, Sourcify, from S11):** the approve sites in the in-scope code are (a)
  asset → AM for the exact deposit amount, (b) asset → router `forceApprove(MAX)`, (c) eETH → weETH contract inside
  `weETH.wrap` from the router's context — all three are either consumed or covered by the 4 rows above.
- **No finding.** S28's "no payable candidate" verdict is unchanged.

## 4. Honest limits of this measurement

- **UNKNOWN:** the *universe* of spenders is not enumerable without `Approval` logs (no mapping iteration on chain),
  and logs are currently unreachable (§5). A live allowance to an address outside the candidate set would be
  invisible to this matrix. The set is protocol-complete (every address the contracts are wired to, from both the
  treasury getter and the pools-service config) but not world-complete; the static backstop in §3 is what closes
  the gap, not the call matrix alone.
- **OBSERVED / measurement hazard:** the stETH float moved `0.025625193793031604 → 0.025626723819231581`
  (+1.530e-6, +0.006 %) between the S64 pin (26,719,752) and this pin. stETH is a rebasing token, so a
  `balanceOf` delta across a rebase is **not** user flow — the "zero user flow" readings of S61/S62/S64 must always
  be qualified by whether the window spans a rebase. (**HYPOTHESIS:** this delta is a rebase, not a transfer;
  a `Transfer` census would decide it, and that path is blocked by §5.)
- The `getAmmPoolServiceConfiguration` probe reverts on the stETH/weETH **service** addresses used here
  (`0x0ccccdc5…`, `0x6966defb…`); their AMs were taken from the treasuries' `ammAssetManagement()` instead
  (`0xb8a45110…`, `0x087b4042…`), which agree with S26. **UNKNOWN:** whether those two service proxies expose a
  different config getter — not needed here, since the AM addresses are known from two other sources.

## 5. M-204b METHOD (binding) — RPC capability changed since 2026-12-27 05:10Z

| endpoint | deep `eth_getLogs` (15.34 M) | head `eth_call` | deep `eth_getCode` |
|---|---|---|---|
| `rpc.mevblocker.io` | **403** (worked at 05:10Z) | **403** (worked at 06:00Z) | — |
| `ethereum-rpc.publicnode.com` | 403 | **200** | 403 (archive-gated) |
| `eth.llamarpc.com`, `eth.drpc.org`, `1rpc.io/eth`, `eth-mainnet.publicapi.blastapi.io` | 403 | — | — |
| `eth.merkle.io` | 429 | — | **200** (4413 B at block 15,346,530) |
| `rpc.flashbots.net` | 400 | — | — |

Consequences for later ticks: **head-state probes → publicnode; deep state → merkle (code/single calls only);
deep logs → nothing available.** Any queued item that needs `eth_getLogs` history (M-008 flow attribution, the
25-token `resid` lattice, the stETH open↔close per-tx pairing) is **blocked on infrastructure, not on method** —
record it as such instead of re-running failing scans.

## 6. Queue

- Class closed; no new surface opened. Standing watch remains the only routine item, now pointed at publicnode
  (`RPC=` override) because mevblocker 403s `eth_call`.
- If logs come back, the single highest-value use is the §4 rebase question and the S44 `resid` lattice, not
  another watch tick.
