# S56 — ipToken mint/burn ledger reconciliation over FULL life (M-182, M-183)

Tick: 2026-12-27T03:37Z · stage `post_window_readonly` · read-only throughout
(`eth_getCode`, `eth_getBlockByNumber`, `eth_getLogs`, `eth_call`). No fork, no transaction, no gate op,
no wrapper.

Closes the queued next action of S55: the definitive mint/burn-accounting test that archive logs (M-179,
`rpc.mevblocker.io`) made possible for the first time.

> **Concurrent-tick note.** A parallel tick published `findings/S56-IPTOKEN-MINTBURN-RECONCILE.md` at
> 03:30Z closing ipstETH at pin 26,718,864. This file is an *independent* re-derivation at pin 26,718,956
> (different harness, batched JSON-RPC) that reproduces its numbers exactly, and extends the test to
> ipweETH. Where the two files disagree only in head pin, the pin is the difference.

## 0. Test definition

For a *non-upgradeable* ipToken, total supply can only change through `Transfer(0x0 -> X)` (mint) and
`Transfer(X -> 0x0)` (burn) events emitted by the token itself. Therefore:

```
Σ mint(value) − Σ burn(value)  over blocks [deploy, head]   ==   totalSupply(pin)     for every pin
```

Any deviation is either a hidden mint (event-less supply change, e.g. storage write, re-basing, or a
`_mint`-bypass) or a ledger race. Token transfers between holders ("moves") cancel out and must not affect
the identity. This is reproducible from clean state: the harness re-derives everything from `eth_getLogs`.

Harness: `findings/harness/iptoken-mintburn-ledger.py`
(`deploy` = binary search of the first block with code; `ledger` = resumable, JSON-RPC-batched window scan).

## 1. Deployment pins (OBSERVED)

```
python3 findings/harness/iptoken-mintburn-ledger.py deploy 0xc40431b6C510AeB45Fbb5e21E40D49F12b0c1F0c 18000000 18660000
-> {"first_block": 18307277, "code_size": 4027, "timestamp": 1696786487,
    "block_hash": "0x35b5f9ff69e9caedaae10c5f7d0a1892ccad39aceb56ece6743a9f7a8ee74783", "prev_block_code": 0}

python3 findings/harness/iptoken-mintburn-ledger.py deploy 0xaC5B04988BC71bEE96f8D93040777Db3ef166125 19000000 20000000
-> {"first_block": 19339047, "code_size": 5577, "timestamp": 1709280671,
    "block_hash": "0x50d702d728b04f720eee2ca5ada194291d9871b7416c0d1f9c892d7cb300782a", "prev_block_code": 0}
```

- OBSERVED: ipstETH code first present at **18,307,277** (2023-10-08T14:54:47Z), 4,027 B runtime;
  ipweETH at **19,339,047** (2024-03-01T08:11:11Z), 5,577 B runtime. `code_size(deploy−1) = 0` on both.
- INFERRED: the S1 table's "eth 2023-11-27 / weETH 2024-03-14" deployment dates are the *pool* deployments;
  the *token* contracts predate them by ~7 weeks and ~13 days respectively.

## 2. Full-life log censuses (OBSERVED)

```
python3 findings/harness/iptoken-mintburn-ledger.py ledger 0xc40431b6C...1F0c 18307277 26718956 \
        findings/snapshots/ledger-20261227T0330Z/ipstETH-windows.jsonl 20
python3 findings/harness/iptoken-mintburn-ledger.py ledger 0xaC5B04988...61625 19339047 26718956 \
        findings/snapshots/ledger-20261227T0330Z/ipweETH-windows.jsonl 20
```

| token | windows | errors | logs | mints | burns | moves | first log | last log |
|---|---|---|---|---|---|---|---|---|
| ipstETH | 842 (8,411,680 blk) | **0** | 827 | 247 | 219 | 361 | 18,326,414 | 26,625,218 |
| ipweETH | 738 (7,379,910 blk) | **0** | 175 | 46 | 47 | 82 | 19,342,935 | 26,625,218 |

Coverage verified contiguous (`from == prev.to + 1` over every window on both tokens), ending exactly at
the requested head pin 26,718,956. Zero windows failed on either token, so the census is complete, not
sampled.

```
ipstETH DONE windows=842 errors_total_windows=0 sum_mints=2494048967586431985263 \
        sum_burns=2467949107570514168611 net=26099860015917816652
ipweETH DONE windows=738 errors_total_windows=0 sum_mints=325684086735701930898 \
        sum_burns=325245401823540935028 net=438684912160995870
```

## 3. Reconciliation at every pin measured (OBSERVED, exact)

`totalSupply()` read with `eth_call({"to":token,"data":"0x18160ddd"}, block)` on `rpc.mevblocker.io`;
cumulative net recomputed from the per-event ledger with a block cutoff.

```
== ipstETH  pin        totalSupply            cum_net                diff    (run)
   19000000  1562076969555827392190  1562076969555827392190   0      (A)
   20000000   439634692469027464423   439634692469027464423   0      (B)
   21000000   316697445589786217301   316697445589786217301   0      (A)
   22000000   252898747734239360550   252898747734239360550   0      (B)
   23000000   247325481281794265513   247325481281794265513   0      (A)
   24000000   198884741615751629465   198884741615751629465   0      (B)
   25000000   183947030941444498675   183947030941444498675   0      (A)
   26000000    27951670697683436046    27951670697683436046   0      (B)
   26718956    26099860015917816652    26099860015917816652   0      (A,B)


== ipweETH  pin        totalSupply            cum_net                diff
   20000000  289567694371445507141  289567694371445507141    0
   22000000  128981651013167224988  128981651013167224988    0
   24000000  105114654829563434473  105114654829563434473    0
   26000000   15755761572094560349   15755761572094560349    0
   26718956    438684912160995870    438684912160995870      0
```
(run A = first `eth_call` pass on `rpc.mevblocker.io` at pins 19/21/23/25 M + head; run B = second pass at
20/22/24/26 M + head, after `ethereum-rpc.publicnode.com` returned HTTP 403 on historical `eth_call`.)

**M-182 (OBSERVED):** ipstETH `Σmint − Σburn == totalSupply` to **0 wei at nine pins** (19/20/21/22/23/24/25/26 M + head), over its
entire life (842 windows, 827 events, 0 fetch errors, 0 coverage gaps).
**M-183 (OBSERVED):** ipweETH `Σmint − Σburn == totalSupply` to **0 wei at five pins** (20/22/24/26 M + head), over its
entire life (738 windows, 175 events, 0 fetch errors, 0 coverage gaps).

Raw: `findings/snapshots/ledger-20261227T0330Z/{ipstETH,ipweETH}-windows.jsonl` (per-window record, every
event with block, tx hash, kind, value) + `{ipstETH,ipweETH}-ledger-batch.log`.

## 4. Structure of the ledger (OBSERVED, context only)

- ipstETH: 361 of 827 logs are holder-to-holder moves (LPs transferring ipTokens, incl. the single
  M-180 Balancer exit at 26,625,218); these cancel out of the identity and were confirmed not to.
- Paired full exits are visible and exact, e.g. ipstETH mint 199.963329185741018040 @18,335,125
  (`0x62f8fc74…`) and the identical burn @18,812,028 (`0x692cde94…`); ipweETH mint
  52.357197586191417344 @19,453,517 (`0xe508ed61…`) and identical burn @21,170,084 (`0xdaa66d2b…`).
- Supply trajectory is monotone-with-exits, not rebasing: 1,562.08 ipstETH @19.0M → 316.70 @21.0M →
  183.95 @25.0M → 26.10 now; ipweETH 289.57 → 0.4387 now. No supply discontinuity without a matching
  Transfer log anywhere in 8.4M / 7.4M blocks.

## 5. Verdict

**No finding.** The mint/burn accounting of ipstETH and ipweETH is exact over their full histories at five
independent pins. HYPOTHESIS (mint-by-bypass / hidden-supply) is **CLOSED (measured, negative)** for these
two assets. Residual: the two legacy ipTokens (ipUSDC `0x7c0e…1a88`, ipUSDT `0x9Bd2…edC6`) are older
(2023-04 era, ~9.7M blocks each) and not yet reconciled — queued, not implied.

## 6. Method traps (NEW, binding)

- **Sustained single-request `eth_getLogs` traffic to `rpc.mevblocker.io` degrades after ~10 calls**:
  measured 21 windows/60 s sequential (~2.8 s/window) versus 0.2 s/call for a cold single call. A
  4-thread pool stalled entirely (10 windows in 2.5 min, then no progress for >3 min). **Do not parallelise
  with threads.**
- **JSON-RPC batching is the correct lever**: 20 `eth_getLogs` in one POST returned in 0.5 s, and 811
  windows completed in <300 s with 0 errors. Batch size 20 is safe on this endpoint; use it for every broad
  census.
- One batch can still hang under load (first ipweETH attempt hit the 260 s timeout at 620/738 windows);
  the harness is **resumable** and the rerun finished the remaining 118 windows with 0 errors — always
  resume rather than restart.
- `ethereum-rpc.publicnode.com` returns **HTTP 403** for historical `eth_call` at pins 19–26 M (the
  pruned-state/10-address family of limits from S54 applies); `rpc.mevblocker.io` serves historical
  `eth_call`, `eth_getCode` and `eth_getBlockByNumber` at 18.3 M depth without complaint.

## 7. Status

- Stage `post_window_readonly`; grant still expired (2026-12-25T04:45Z); renewal operator-held
  (`findings/RENEWAL-REQUEST.md`).
- S28 verdict unchanged: no payable candidate.
- **Next:** (a) run the same ledger reconciliation for ipUSDC + ipUSDT (legacy, ~9.7 M blocks each ≈ 970
  windows per token, batched ~5 min each) to close the class on 4/4 ipTokens; (b) keep the standing watch
  (i)–(xii) at a fresh pin; (c) do NOT re-derive M-174/175/177/178, the v1 balance sheet, or the surplus
  decomposition.
