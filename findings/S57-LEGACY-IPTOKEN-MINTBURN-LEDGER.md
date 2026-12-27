# S57 — Legacy ipToken mint/burn ledger reconciliation over FULL life (M-184, M-185)

Tick: 2026-12-27T03:45Z (head pin `26,719,054`) · stage `post_window_readonly` · read-only throughout
(`eth_getCode`, `eth_getStorageAt`, `eth_getLogs`, `eth_call`). No fork, no transaction, no gate op, no wrapper.

Closes the queued next action of S56 §7(a): run the same full-life mint/burn reconciliation on the two
**legacy** ipTokens, `ipUSDC` `0x7c0e…1a88` and `ipUSDT` `0x9Bd2…edC6`, whose mint path is Joseph-gated
(`IPOR_327`, S11/M-018) and therefore the only place a nonzero deviation would be interesting.

## 0. Premise — the tokens are non-upgradeable (OBSERVED)

For a non-upgradeable ERC-20, total supply can only change through `Transfer(0x0 -> X)` (mint) and
`Transfer(X -> 0x0)` (burn). Any hidden supply change (direct storage write, rebase, `_mint`-bypass) would
break `Σmint − Σburn == totalSupply`.

```
python3 (eth_getCode / eth_getStorageAt at latest via publicnode)  ->
ipUSDC codesize 4412 implslot 0x000..0 adminslot 0x000..0
ipUSDT codesize 4412 implslot 0x000..0 adminslot 0x000..0
```

- OBSERVED: both legacy ipTokens carry **4,412 B** runtime and **EIP-1967 implementation slot = 0** and
  **admin slot = 0** at latest ⇒ no proxy, no upgrade path ⇒ code is immutable (matches S11/M-018:
  stock OZ ERC20 4.9/4.4.1, no permit, no hooks). The event-only premise holds.
- OBSERVED: `eth_getCode` is empty at block `15,000,000` and `4,412 B` at `15,500,000` for both tokens
  ⇒ deployment lies inside that range; first mint log at `15,352,447` (ipUSDC) / `15,352,412` (ipUSDT).

## 1. Full-life censuses (OBSERVED)

Harness `findings/harness/iptoken-mintburn-ledger.py` (`ledger` mode, resumable, JSON-RPC-batched, 20
`eth_getLogs`/POST). Scanned the contiguous range `[15,000,000 .. 26,719,054]` (1,172 windows of 10,000)
per token; starting before deploy is safe because no code (and therefore no Transfer log) exists earlier.

```
python3 findings/harness/iptoken-mintburn-ledger.py ledger \
  0x7c0e72f431FD69560D951e4C04A4de3657621a88 15000000 26719054 \
  findings/snapshots/ledger-20261227T0345Z/ipUSDC-windows.jsonl 20
python3 findings/harness/iptoken-mintburn-ledger.py ledger \
  0x9Bd2177027edEE300DC9F1fb88F24DB6e5e1edC6 15000000 26719054 \
  findings/snapshots/ledger-20261227T0345Z/ipUSDT-windows.jsonl 20
```

| token | windows | errors | gaps | logs | mints | burns | moves | first log | last log |
|---|---|---|---|---|---|---|---|---|---|
| ipUSDC | 1172 (11,719,055 blk) | **0** | **0** | 4190 | 1417 | 1227 | 1546 | 15,352,447 | 26,625,218 |
| ipUSDT | 1172 (11,719,055 blk) | **0** | **0** | 2516 | 676 | 680 | 1160 | 15,352,412 | 26,625,218 |

```
ipUSDC DONE windows=1172 errors_total_windows=0 sum_mints=25153384868341598276906305 \
        sum_burns=25083188388237686001439267 net=70196480103912275467038
ipUSDT DONE windows=1172 errors_total_windows=0 sum_mints=25421769991501473673590589 \
        sum_burns=25408930354330697384330605 net=12839637170776289259984
```

Coverage verified contiguous (`from == prev.to + 1` over every window on both tokens, `gaps=0`), ending
exactly at the requested head pin. Zero windows failed ⇒ complete, not sampled. Both share the same last
log block `26,625,218` — the single third-party Balancer V3 proportional exit already recorded as M-180.

## 2. Reconciliation at every pin measured (OBSERVED, exact)

`totalSupply()` read with `eth_call("0x18160ddd")` at each pin (mevblocker for historical, publicnode for
head); cumulative net recomputed from the per-event ledger with a block cutoff.

```
python3 findings/harness/ledger-reconcile.py <windows.jsonl> <token> 16000000 18000000 20000000 \
        22000000 24000000 26000000 26719054
```

```
== ipUSDC  pin        totalSupply                 cum_net                       diff
   16000000    613845992165125252569763    613845992165125252569763          0
   18000000   4158573566637653414253364   4158573566637653414253364          0
   20000000   1346897063349146690256698   1346897063349146690256698          0
   22000000   1617082910163916106241260   1617082910163916106241260          0
   24000000    185372738150272183191904    185372738150272183191904          0
   26000000     70285196107979743486821     70285196107979743486821          0
   26719054     70196480103912275467038     70196480103912275467038          0

== ipUSDT  pin        totalSupply                 cum_net                       diff
   16000000    472968384360045612573154    472968384360045612573154          0
   18000000   3758884668904304027089082   3758884668904304027089082          0
   20000000   1039866432765892075717812   1039866432765892075717812          0
   22000000    647743872390334331461535    647743872390334331461535          0
   24000000    168581378009403253269451    168581378009403253269451          0
   26000000     12853648119185641733705     12853648119185641733705          0
   26719054     12839637170776289259984     12839637170776289259984          0
```

**M-184 (OBSERVED):** ipUSDC `Σmint − Σburn == totalSupply` to **0 wei at seven pins** (16/18/20/22/24/26 M + head
`26,719,054`), over its entire life (1,172 windows, 4,190 events, 0 fetch errors, 0 gaps).
**M-185 (OBSERVED):** ipUSDT same test, **0 wei at seven pins**, full life (1,172 windows, 2,516 events,
0 fetch errors, 0 gaps).

⇒ The mint/burn-accounting class is now **CLOSED (measured, negative) for 4 of 4 ipTokens**
(ipstETH M-182, ipweETH M-183, ipUSDC M-184, ipUSDT M-185).

## 3. Independent Δ-supply cross-check (OBSERVED)

Sampled three 10,000-block windows per token (stride across the life); compared the observed totalSupply
change (archive `eth_call` at `w0−1` and `w1`) to the net of mint/burn events inside the window.

```
== ipUSDC dSupply cross-check ==
win 17000000..17009999 n=6 net=-1050478903942184366879 dSupply=-1050478903942184366879 OK
win 21000000..21009999 n=0 net=0 dSupply=0 OK
win 25000000..25009999 n=0 net=0 dSupply=0 OK
ipUSDC: 3/3 windows OK
== ipUSDT dSupply cross-check ==
win 17000000..17009999 n=9 net=5076990239881145949182 dSupply=5076990239881145949182 OK
win 21000000..21009999 n=0 net=0 dSupply=0 OK
win 25000000..25009999 n=0 net=0 dSupply=0 OK
ipUSDT: 3/3 windows OK
```

Rules out a clean event-stream gap independent of the global sum. (First attempt used 7 windows/token; the
endpoint rate-limited — HTTP 403 — so the sample was reduced to 3/token and re-run with backoff.)

## 4. Structure (OBSERVED, context only)

- ipUSDC: 1,546 of 4,190 logs are holder moves (cancel out of the identity). Largest single mint
  `481,896,016,376,417,217,301,417` @16,484,059; largest burn `588,782,881,129,751,148,475,264` @22,022,462.
- ipUSDT: 1,160 of 2,516 logs are moves. Largest mint and largest burn are the **same value**
  `481,881,159,673,453,316,929,271` — mint @16,553,355, identical burn @16,804,439 ⇒ a paired full LP exit,
  consistent with the exact-pairing pattern already seen on ipstETH/ipweETH.
- Supply trajectory ends at ipUSDC `70,196.480103912275467038` and ipUSDT `12,839.637170776289259984`
  (both readable via publicnode at latest).

## 5. Verdict

**No finding.** The mint/burn accounting of the two legacy ipTokens is exact over their full histories at
seven independent pins each, with an independent Δ-supply cross-check. The HYPOTHESIS "hidden/event-less
supply change (mint-by-bypass, rebase, direct storage write)" is **CLOSED (measured, negative) for all four
in-scope ipTokens**. S28 verdict unchanged: no payable candidate.

Raw: `findings/snapshots/ledger-20261227T0345Z/{ipUSDC,ipUSDT}-windows.jsonl` (per-window record with every
event: block, tx hash, kind, value) + `{ipUSDC,ipUSDT}-ledger.log`, `{ipUSDC,ipUSDT}-reconcile.txt`,
`dsupply-xcheck.txt`.

## 6. Method notes (binding, incremental)

- Two full-life reconciles of a **legacy** ipToken (1,172 windows each, ~1,600 events/token) fit in one
  tick when JSON-RPC-batched at 20: ipUSDC ≈ 8 min, ipUSDT ≈ 6 min, 0 errors. The mid-life windows (dense
  LP activity) run slower (~1.2 s/window) than the quiet tail (~0.5 s/window).
- Historical `eth_call` on `rpc.mevblocker.io` is **rate-limited under sustained census load** (intermittent
  HTTP 403 / read timeout on individual pins); retry with backoff, and read `latest` from
  `ethereum-rpc.publicnode.com` (which 403s on *historical* `eth_call` but serves `latest` cleanly).

## 7. Status

- Stage `post_window_readonly`; grant still expired (2026-12-25T04:45Z); renewal operator-held
  (`findings/RENEWAL-REQUEST.md`).
- S28 verdict unchanged: no payable candidate.
- **Next:** (a) resume the standing watch (i)–(xii) at a fresh pin (last measured `26,718,639`); (b) the
  remaining unexplored classes are AMM/vault accounting already decomposed in M-158/M-171/M-174/M-175 and
  the stETH exit wall (real, not payable); (c) do NOT re-open M-174/175/177/178, the v1 balance sheet, or
  the four ipToken ledgers.
