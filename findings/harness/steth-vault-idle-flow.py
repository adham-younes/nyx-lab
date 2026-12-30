#!/usr/bin/env python3
"""S88: is the stETH AM vault's idle stock replenished? Event-based test over a multi-hour window.

Read-only: eth_blockNumber / eth_getLogs / eth_call / eth_getBlockByNumber. No transaction, no fork.

S26/M-086 recorded "idle byte-identical over 120 blocks"; S30 refined the same window. Both are
*samples*. This probe asks the question the samples cannot: does anything actually MOVE stETH in or
out of the vault, and does the observed net flow explain the idle delta between two endpoints?

Also re-derives the max single redeem (the exit wall) in ipstETH at the head pin, so the wall is
carried as a number rather than a phrase.

usage: python3 steth-vault-idle-flow.py [blocks]
       python3 steth-vault-idle-flow.py --from <frm> [--to <to>] [--events]

The --from form decides a dated window in the past (drpc getLogs is limited to 100-block ranges on
the free plan, so the scan is chunked at 100). --events lists every vault-involving transfer with its
block, direction, amount and counterparty, which is what a cadence prediction needs.
"""
import json
import sys
import urllib.request

from Crypto.Hash import keccak

RPCS = [
    "https://eth.drpc.org",
    "https://ethereum-rpc.publicnode.com",
    "https://eth.mevblocker.io",
]
STETH = "0xae7ab96520DE3A18E5e111B5EaAb095312D7fE84"
VAULT = "0xb8a451107a9f87fde481d4d686247d6e43ed715e"
TREASURY = "0x63395EDAF74a80aa1155dB7Cd9BBA976a88DeE4E"
IPSTETH = "0xc40431b6C510AeB45Fbb5e21E40D49F12b0c1F0c"
TRANSFER = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"


def sel(sig):
    return "0x" + keccak.new(digest_bits=256, data=sig.encode()).hexdigest()[:8]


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


def call(to, data, blk="latest"):
    try:
        return rpc("eth_call", [{"to": to, "data": data}, hex(blk)])
    except Exception as e:  # noqa: BLE001
        return f"ERR {e}"


def uint(h):
    return int(h, 16) if isinstance(h, str) and h.startswith("0x") else None


def addr_from_topic(t):
    return "0x" + t[-40:]


def logs_chunked(addr, frm, to, chunk=100):
    out, cur = [], frm
    while cur <= to:
        hi = min(cur + chunk - 1, to)
        out += rpc("eth_getLogs", [{"address": addr, "fromBlock": hex(cur), "toBlock": hex(hi),
                                    "topics": [TRANSFER]}])
        cur = hi + 1
    return out


def main():
    args = sys.argv[1:]
    head = int(rpc("eth_blockNumber", []), 16)
    hdr = rpc("eth_getBlockByNumber", [hex(head), False])
    show_events = "--events" in args
    args = [a for a in args if a != "--events"]
    if args[:1] == ["--from"]:
        frm = int(args[1])
        to = int(args[3]) if args[2:3] == ["--to"] else head
    else:
        span = int(args[0]) if args else 1900
        frm, to = head - span, head
    print(f"# head={head} ({hex(head)}) ts={int(hdr['timestamp'], 16)} window=[{frm},{to}] span={to-frm}")
    print(f"# stETH={STETH} vault={VAULT} treasury={TREASURY}")

    logs = logs_chunked(STETH, frm, to)
    print(f"# Transfer logs on stETH in window: {len(logs)}")

    vlow = VAULT.lower()
    inflow = outflow = 0
    n_in = n_out = 0
    events = []
    for lg in logs:
        f = addr_from_topic(lg["topics"][1]).lower()
        t = addr_from_topic(lg["topics"][2]).lower()
        v = int(lg["data"], 16)
        if t == vlow:
            inflow += v
            n_in += 1
            events.append((int(lg["blockNumber"], 16), "in", v, f, lg["transactionHash"]))
        if f == vlow:
            outflow += v
            n_out += 1
            events.append((int(lg["blockNumber"], 16), "out", v, t, lg["transactionHash"]))
    print(f"# vault inflows  : n={n_in} sum={inflow} ({inflow/1e18:.18f} stETH)")
    print(f"# vault outflows : n={n_out} sum={outflow} ({outflow/1e18:.18f} stETH)")
    print(f"# net flow       : {inflow - outflow} ({ (inflow-outflow)/1e18:+.18f} stETH)")

    if show_events:
        print("# vault-involving transfers (block, dir, stETH, counterparty, tx):")
        for b, d, v, c, tx in sorted(events):
            print(f"  {b}  {d:3s}  {v/1e18:.18f}  {c}  {tx}")

    idle_fn = sel("balanceOf(address)")
    idle_head = uint(call(STETH, idle_fn + "00" * 12 + VAULT[2:].lower(), to))
    idle_frm = call(STETH, idle_fn + "00" * 12 + VAULT[2:].lower(), frm)
    idle_frm = uint(idle_frm) if isinstance(idle_frm, str) and idle_frm.startswith("0x") else None
    print(f"# idle at {frm}: {idle_frm} ({'n/a' if idle_frm is None else f'{idle_frm/1e18:.18f}'})")
    print(f"# idle at {to}: {idle_head} ({idle_head/1e18:.18f})")
    if idle_frm is not None:
        d = idle_head - idle_frm
        print(f"# idle delta     : {d} ({d/1e18:+.18f} stETH) | explained by net flow: {d == inflow - outflow}")

    rate_fn = sel("getIpTokenExchangeRate(address)")
    rate = uint(call("0x16d104009964e694761C0bf09d7Be49B7E3C26fd", rate_fn + "00" * 12 + STETH[2:].lower(), to))
    supply = uint(call(IPSTETH, sel("totalSupply()"), to))
    tfloat = uint(call(STETH, idle_fn + "00" * 12 + TREASURY[2:].lower(), to))
    bound = 2277276098728179930  # measured: largest OK IERC4626.withdraw from the treasury at this pin
    print(f"# rate={rate} supply={supply} treasury_float={tfloat}")
    print(f"# withdraw bound (measured) = {bound} ({bound/1e18:.18f} stETH)")
    if rate and supply:
        ceil_ip = bound * 10**18 // rate
        print(f"# exit wall in ipstETH = {ceil_ip} ({ceil_ip/1e18:.18f}) = {100*ceil_ip/supply:.4f}% of supply")


if __name__ == "__main__":
    main()
