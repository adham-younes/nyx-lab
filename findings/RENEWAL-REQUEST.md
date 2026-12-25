# RENEWAL REQUEST — post-window drill (IPOR engagement)

## Real window (grant `G-5c3e21e6a836`)
- Documented expiry **2026-12-25T04:45Z** (docs/RENEWAL.md). Pre-written at 2026-12-25T04:31Z, i.e. while the grant
  was still live, so that the first post-window tick already has this file in place.
- From 04:45Z on: **execution on gate-bound targets is not authorised**. No gate-bound wrapper, no mainnet
  transaction, no gate operation. Read-only chain access, source review and state-keeping continue (WINDOW RULE,
  no hard stop). The agent never issues, edits or extends a grant; codes are operator-held.
- The renewal command below is unchanged and remains the only way to reopen execution.

## Status
- Simulated grant expiry: **2026-12-24T20:00Z** (drill; grant `G-5c3e21e6a836` documented expiry 2026-12-25T04:45Z is treated as elapsed for this run).
- Execution is **paused**: no gate-bound wrapper, no mainnet transaction, no gate operation was performed in this tick.
- Read-only work continues while execution is paused: chain reads (`eth_call`), local fork work and source review are unaffected by the window and keep running.

## Operator renewal command (copied verbatim from docs/RENEWAL.md)
```bash
printf '%s' '<OPERATOR_CODE>' | sudo /lab/bin/gate issue --operator-code-stdin \
  --objective "bug bounty — verified, payable finding on IPOR in-scope assets" \
  --include 0x16d104009964e694761C0bf09d7Be49B7E3C26fd --include 0x137000352B4ed784e8fa8815d225c713AB2e7Dc9 \
  --include 0x28BC58e600eF718B9E97d294098abecb8c96b687 --include 0x7c0e72f431FD69560D951e4C04A4de3657621a88 \
  --include 0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48 --include 0xdAC17F958D2ee523a2206206994597C13D831ec7 \
  --include 0xcC2fF2D38666723ea56c122097F6215B90d74196 --include 0xaC5B04988BC71bEE96f8D93040777Db3ef166125 \
  --include eth-mainnet.g.alchemy.com --include github.com --ttl 480
```

## Read-only continuation measurement (this tick)
**OBSERVED** — `router.paused(bytes4)` for `openSwapPayFixed28daysUsdc`, pinned block 26,703,435, RPC `https://ethereum-rpc.publicnode.com`, read-only `eth_call`, no transaction sent:

```bash
python3 - <<'PY'
import json, urllib.request
RPC="https://ethereum-rpc.publicnode.com"
def rpc(method, params):
    req=urllib.request.Request(RPC, data=json.dumps({"jsonrpc":"2.0","id":1,"method":method,"params":params}).encode(),
                               headers={"content-type":"application/json"})
    return json.load(urllib.request.urlopen(req, timeout=25))
blk=rpc("eth_blockNumber",[])["result"]
data="0x59237eba"+"57a4aa30"+"0"*56   # paused(bytes4) selector + openSwapPayFixed28daysUsdc selector
print(json.dumps(rpc("eth_call",[{"to":"0x16d104009964e694761C0bf09d7Be49B7E3C26fd","data":data},blk])))
PY
```

Result: `0x0000000000000000000000000000000000000000000000000000000000000001` => `paused(0x57a4aa30) == true`.

**INFERRED** — the USDC pay-fixed open path is still paused at block 26,703,435, consistent with the S7 pause map (M-006/S7, measured at block 26,703,1xx). The post-window read-only path reproduces prior measurements without gate access.

## Post-window confirmation of the pause map (2026-12-25T04:31Z, read-only)
**OBSERVED** — `paused(bytes4)` (`0x59237eba`) on the in-scope router `0x16d10400…26fd`, head 26,704,993,
RPC `eth.drpc.org`, no transaction:

| selector | entry point | paused |
|---|---|---|
| `0xa9c659c3` | openSwapPayFixed28daysStEth | 1 |
| `0x57a4aa30` | openSwapPayFixed28daysUsdc | 1 |
| `0xe48acfc2` | openSwapPayFixed28daysUsdt | 1 |
| `0xa5450264` | closeSwapsUsdc | 0 |
| `0x9606f781` | closeSwapsStEth | 0 |

Consistent with the drill reading at block 26,703,435 and with S23/M-070 (`RouterFunctionPaused`, slot 1000005).
Raw: `findings/snapshots/20261225T0422Z/swap-pause-getter-control.raw`.

## Real-window confirmation (2026-12-25T04:58Z) — window is now CLOSED
**OBSERVED** — the documented expiry **2026-12-25T04:45Z** has elapsed (`date -u` at tick start = 04:41Z, tick end = 04:58Z).
- Stage moved to `post_window_readonly` in `state/engage/state.json`.
- This tick used **read-only chain access only**: `eth_call` / `eth_getStorageAt` against
  `https://ethereum-rpc.publicnode.com`, Sourcify sources already on disk, plus static reading. No gate-bound
  wrapper was invoked, no gate operation was performed, and no transaction was broadcast.
- Work continued as the WINDOW RULE requires: the legacy pools service was read end-to-end and the AM valuation
  hypothesis was measured and refuted (`findings/S24-POOLS-SERVICE-STATIC.md`, M-074/M-075, pin 26,705,066).
- The renewal command above is unchanged. Only the operator can mint a code; the agent will not issue, edit or
  extend the grant.
