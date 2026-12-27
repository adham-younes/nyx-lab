# S56 — ipToken mint/burn ledger reconciliation (full life): ipstETH residual = 0

**Stage** `post_window_readonly` (grant `G-5c3e21e6a836` documented expiry 2026-12-25T04:45Z elapsed;
execution on gate-bound targets not authorised). **No fork, no transaction, no gate operation, no wrapper.**
**Tick** 2026-12-27T03:10–03:30Z. **Head pinned** `26,718,864`.
**RPC** `https://rpc.mevblocker.io` (keyless archive). **Raw** `findings/snapshots/reconcile-20261227T0310Z/ipstETH.txt`.
**Harness** `findings/harness/iptoken-mintburn-reconcile.py` (new, read-only; `eth_blockNumber` / `eth_getCode` /
`eth_call` / `eth_getLogs` only).

Exact command:

```bash
python3 findings/harness/iptoken-mintburn-reconcile.py \
  0xc40431b6C510AeB45Fbb5e21E40D49F12b0c1F0c ipstETH 26718864
```

> **VERDICT — no finding.** The definitive mint/burn-accounting test for ipstETH passes to **0 wei**:
> `Σ(mint) − Σ(burn)` over the token's **full life** equals the on-chain `totalSupply` exactly, and an
> independent per-window `Δsupply` cross-check agrees on every sampled window. There is **no non-event supply
> change and no hidden mint/burn path**. The mint/burn accounting class (S11/M-018 surface) is **CLOSED for
> ipstETH**. S28's verdict (no payable candidate) stands.

---

## 1. M-182 (OBSERVED) — ipstETH full-life ledger reconciliation `Σmint − Σburn == totalSupply`

| item | value |
|---|---|
| token | ipstETH `0xc40431b6C510AeB45Fbb5e21E40D49F12b0c1F0c` (immutable, not a proxy) |
| head pinned | `26,718,864` |
| `decimals` | `18` |
| deploy block (first non-empty `eth_getCode`) | `18,307,277` |
| `totalSupply(deploy−1)` / `totalSupply(deploy)` | `0` / `0` (started from zero supply) |
| scan range | `[18,307,277 .. 26,718,864]` = **842 windows** of 10,000 blocks, 6 workers, ~19m35s |
| `Transfer` logs seen | **827** |
| mint events (`from = 0x0`) | **247**, Σ = `2,494,048,967,586,431,985,263` |
| burn events (`to = 0x0`) | **219**, Σ = `2,467,949,107,570,514,168,611` |
| plain transfers (neither side zero) | `361` |
| **`Σ(mint) − Σ(burn)`** | **`26,099,860,015,917,816,652`** |
| **`totalSupply(head)`** | **`26,099,860,015,917,816,652`** |
| **RESIDUAL** | **`0` wei** — **MATCH** |

First mint: block `18,326,414` tx `0x1c447e67…3265` value `9,999,999,999,999,999` (≈0.01 stETH; the pool's first
liquidity seed, ~19k blocks after the contract deploy). Last mint: block `25,049,470`. First burn: `18,359,941`.
Last burn: `26,033,404` value `1,757,794,010,241,805,604` stETH.

**OBSERVED:** the token's supply is fully explained by its emitted `Transfer` events over its entire life. A mint
that did not emit `Transfer(0x0, …)` (or a burn that did not emit `Transfer(…, 0x0)`), a direct storage/write
shortcut to `totalSupply`, or a second mint/burn entry point would each have produced a non-zero residual. None
occurred. This is a pure negative for the class.

## 2. Independent cross-check (M-182b) — observed `Δsupply` == event net, sampled across history

For 15 windows spread over the token's life (every window containing a mint/burn, sampled by stride), the
**observed** `totalSupply` change between window endpoints (`eth_call` at `w1` minus at `w0−1`) was compared to
the net of mint/burn events *inside* the window:

```
window [18320000,18329999] events_net=9999999999999999        dSupply=9999999999999999        OK
window [18330000,18339999] events_net=710458370960129924162   dSupply=710458370960129924162   OK
window [18360000,18369999] events_net=30283374886085606055    dSupply=30283374886085606055    OK
window [18400000,18409999] events_net=43079584497961661672    dSupply=43079584497961661672    OK
window [18480000,18489999] events_net=13065618630515228927    dSupply=13065618630515228927    OK
window [18640000,18649999] events_net=963739981472183651      dSupply=963739981472183651      OK
window [18870000,18879999] events_net=-5494843511735346787    dSupply=-5494843511735346787    OK
window [19020000,19029999] events_net=-10743273170062106271   dSupply=-10743273170062106271   OK
window [19210000,19219999] events_net=-3433349879258105529    dSupply=-3433349879258105529    OK
window [19610000,19619999] events_net=-496881959534755238     dSupply=-496881959534755238     OK
window [20740000,20749999] events_net=-7000000000000000000    dSupply=-7000000000000000000    OK
window [23270000,23279999] events_net=-10000000000000000000   dSupply=-10000000000000000000   OK
window [24180000,24189999] events_net=-1990629891134220471    dSupply=-1990629891134220471    OK
window [24580000,24589999] events_net=12134478459008361       dSupply=12134478459008361       OK
window [25220000,25229999] events_net=-5870564106584024976    dSupply=-5870564106584024976    OK
```

**OBSERVED:** 15/15 windows agree to 0 wei. This rules out an event-stream gap within the sampled windows
independently of the global sum, and confirms the archive `eth_call` needed for `totalSupply(w0−1)`/`w1`
returns correct per-block state.

## 3. Method notes / corrections (binding)

- **CORRECTION to S55 §1 INFERRED:** `rpc.mevblocker.io` **does** serve archive **state**, not only logs. Direct
  proof this tick: `eth_call totalSupply(ipstETH)` at `head−2,000,000` = `183,826,608,326,167,181,763` (a real
  historical supply, different from head), and `eth_getCode` correctly returned empty at `18,000,000` and
  non-empty from `18,600,000`. So `eth_call`/`eth_getCode` at deep historical pins are available keyless →
  per-block `Δsupply` reconciliation is feasible without any fork.
- **Cost of a full-life scan of a quiet emitter:** 842 windows × 10,000 blocks on ipstETH at 6 workers took
  ~19m35s (≈0.8 s/window wall-clock average — some windows are slow server-side even though most return few or
  zero logs). Budget a full tick per token; do **not** attempt two full-life reconciles in one tick.
- `getLogs` range is 10,000 blocks; the `>10000 results` error carries the admissible sub-range (handled by
  recursive subdivision in the harness). No `10,000-result` cap was hit here (max window was small; ipstETH is a
  quiet emitter).

## 4. Scope of the claim (label discipline)

- **OBSERVED (empirical, full life):** ipstETH mint/burn ledger reconciles to 0 wei.
- **INFERRED (not yet measured this tick):** the other three ipTokens (ipUSDC `0x7c0e…1a88`, ipUSDT `0x9Bd2…edC6`,
  ipweETH `0xaC5B…6125`) share the same stock-OZ ERC20 mint/burn code path per S11/M-018 (identical selector sets,
  no permit/hooks, direct mint/burn gated to the router), so the same identity is *expected* to hold. This is an
  inference from shared provenance, **not** a per-token measurement. Queue each of the three for its own
  full-life reconcile to convert INFERRED → OBSERVED.
- **HYPOTHESIS (none new):** no new attack hypothesis is opened; the class is closed for ipstETH.

## 5. STATUS

- Stage `post_window_readonly`; read-only throughout. No transaction, no gate op, no wrapper.
- **S28 VERDICT UNCHANGED:** no payable candidate.
- **Class status:** IpToken **mint/burn accounting** — CLOSED for ipstETH (M-182). Queued: full-life reconcile
  for ipUSDC / ipUSDT / ipweETH (one token per tick), and the standing watch (i)-(xii) at a fresh pin.
