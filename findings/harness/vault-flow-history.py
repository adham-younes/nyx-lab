#!/usr/bin/env python3
"""S92: how often does the stETH AM vault actually move stETH? History, not one window.

S88/M-312 measured ONE wrap/unwrap pair in a 7,200-block window and M-313 turned that single
observation into "cadence 1 cycle / 24 h". A single pair cannot support a cadence. This probe
scans the vault's own stETH Transfer stream over a long lookback and reports the observed
inter-event spacing, so the cadence claim is either confirmed by many cycles or refuted.

Read-only: eth_blockNumber / eth_getLogs / eth_getBlockByNumber. No transaction, no fork.

Positive control (method rule 39): the known pair 26,729,954 (in) / 26,730,004 (out) must appear
in the scan for any lookback >= 4,000 blocks, else the sensor is dead and nothing is reported.

usage: python3 vault-flow-history.py [lookback_blocks] [--chunk N]
"""
import json
import sys
import urllib.request

RPCS = [
    "https://eth.drpc.org",
    "https://ethereum-rpc.publicnode.com",
]
STETH = "0xae7ab96520DE3A18E5e111B5EaAb095312D7fE84"
VAULT = "0xb8a451107a9f87fde481d4d686247d6e43ed715e"
TRANSFER = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
KNOWN = {26729954: "in", 26730004: "out"}


def rpc(method, params, rpcs=RPCS):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    last = None
    for url in rpcs:
        req = urllib.request.Request(
            url, data=body,
            headers={"content-type": "application/json", "user-agent": "nyx-readonly/1.0"})
        try:
            with urllib.request.urlopen(req, timeout=40) as r:
                out = json.loads(r.read())
            if "error" in out:
                last = RuntimeError(f"{url} {method} -> {out['error']}")
                continue
            return out["result"]
        except Exception as e:  # noqa: BLE001 - endpoint fallback
            last = e
    raise last


def addr_from_topic(t):
    return "0x" + t[-40:]


def logs_chunked(addr, frm, to, chunk=100):
    out, cur, fails = [], frm, []
    while cur <= to:
        hi = min(cur + chunk - 1, to)
        try:
            out.extend(rpc("eth_getLogs", [{
                "address": addr,
                "fromBlock": hex(cur),
                "toBlock": hex(hi),
                "topics": [TRANSFER],
            }]))
        except Exception as e:  # noqa: BLE001
            fails.append((cur, hi, str(e)[:120]))
        cur = hi + 1
    return out, fails


def main():
    lookback = int(sys.argv[1]) if len(sys.argv) > 1 else 50000
    chunk = 100
    if "--chunk" in sys.argv:
        chunk = int(sys.argv[sys.argv.index("--chunk") + 1])

    head = int(rpc("eth_blockNumber", []), 16)
    frm = head - lookback
    print(f"# vault stETH Transfer history | head {head} (0x{head:x}) | window [{frm} .. {head}]"
          f" = {lookback} blocks | chunk {chunk}")

    logs, fails = logs_chunked(STETH, frm, head, chunk)
    v = VAULT.lower()
    ev = []
    for lg in logs:
        f, t = addr_from_topic(lg["topics"][1]), addr_from_topic(lg["topics"][2])
        if f.lower() == v:
            ev.append((int(lg["blockNumber"], 16), "out", t, int(lg["data"], 16), lg["transactionHash"]))
        elif t.lower() == v:
            ev.append((int(lg["blockNumber"], 16), "in", f, int(lg["data"], 16), lg["transactionHash"]))
    ev.sort()

    print(f"# stETH Transfer logs in window: {len(logs)} | involving the vault: {len(ev)}"
          f" | chunk failures: {len(fails)}")
    for f_lo, f_hi, err in fails[:5]:
        print(f"#   FAILED [{f_lo}..{f_hi}] {err}")

    # positive control
    seen = {b for b, *_ in ev}
    ctl = [b for b in KNOWN if frm <= b <= head]
    if ctl:
        ok = all(b in seen for b in ctl)
        print(f"# POSITIVE CONTROL known pair {sorted(ctl)} -> {'FOUND' if ok else 'MISSING'}"
              f" ({'sensor live' if ok else 'SENSOR DEAD - numbers below are not results'})")
        if not ok:
            print("# ABORT: positive control failed")
            return 2

    ts_cache = {}

    def ts(b):
        if b not in ts_cache:
            ts_cache[b] = int(rpc("eth_getBlockByNumber", [hex(b), False])["timestamp"], 16)
        return ts_cache[b]

    print(f"{'#':>3} {'block':>10} {'ts':>12} {'dir':>4} {'amount_stETH':>22} {'counterparty':>44} tx")
    for i, (b, d, cp, val, tx) in enumerate(ev, 1):
        print(f"{i:>3} {b:>10} {ts(b):>12} {d:>4} {val/1e18:>22.18f} {cp:>44} {tx}")

    if len(ev) >= 2:
        gaps_b = [ev[i + 1][0] - ev[i][0] for i in range(len(ev) - 1)]
        gaps_s = [ts(ev[i + 1][0]) - ts(ev[i][0]) for i in range(len(ev) - 1)]
        span_b = ev[-1][0] - ev[0][0]
        span_s = ts(ev[-1][0]) - ts(ev[0][0])
        print(f"\n# events={len(ev)} span={span_b} blocks / {span_s} s ({span_s/3600:.2f} h)")
        print(f"# inter-event blocks: min={min(gaps_b)} med={sorted(gaps_b)[len(gaps_b)//2]} max={max(gaps_b)}")
        print(f"# inter-event secs  : min={min(gaps_s)} med={sorted(gaps_s)[len(gaps_s)//2]} max={max(gaps_s)}")
        rate_per_day = len(ev) / (span_s / 86400)
        print(f"# observed rate = {rate_per_day:.2f} vault-transfer events / 24 h"
              f" (S88/M-313 hypothesis: 2.00)")
        print(f"# predicted events for a 2/7200-block cadence over this span:"
              f" {2 * span_b / 7200:.1f} vs observed {len(ev)}")
    else:
        print("\n# fewer than 2 events - no spacing to report")
    return 0


if __name__ == "__main__":
    sys.exit(main())
