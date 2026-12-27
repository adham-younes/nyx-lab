#!/usr/bin/env python3
"""Read-only LOG-based activity census for the in-scope IPOR set.

  python3 log-activity-census.py <to_block> [span] [chunk]

Purpose: the standing watch scores *static* wiring/pause/owner state. This probe
answers a different question: did any real transaction touch the 12 in-scope
contracts (or the router) in the recent window? A balance-changing event on an
in-scope address is activity the static probes cannot see.

eth_getLogs only. No transaction, no fork, no gate operation.
"""
import json
import sys
import time
import urllib.request

RPCS = [
    "https://ethereum-rpc.publicnode.com",
    "https://eth.drpc.org",
]

ADDRESSES = {
    "router":     "0x16d104009964e694761C0bf09d7Be49B7E3C26fd",
    "treasEth":   "0x63395EDAF74a80aa1155dB7Cd9BBA976a88DeE4E",
    "treasWeEth": "0xcC2fF2D38666723ea56c122097F6215B90d74196",
    "treasUsdc":  "0x137000352B4ed784e8fa8815d225c713AB2e7Dc9",
    "treasUsdt":  "0x28BC58e600eF718B9E97d294098abecb8c96b687",
    "storUsdc":   "0xB3d1c1aB4D30800162da40eb18B3024154924ba5",
    "storUsdt":   "0x364f116352EB95033D73822bA81257B8c1f5B1CE",
    "storWeEth":  "0x77Fe3a8E8d1d73Df54Ca07674Bf1bD6C5841e3b5",
    "ipUSDC":     "0x7c0e72f431FD69560D951e4C04A4de3657621a88",
    "ipUSDT":     "0x9Bd2177027edEE300DC9F1fb88F24DB6e5e1edC6",
    "ipweETH":    "0xaC5B04988BC71bEE96f8D93040777Db3ef166125",
    "ipstETH":    "0xc40431b6C510AeB45Fbb5e21E40D49F12b0c1F0c",
}

KNOWN_TOPICS = {
    "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef": "Transfer",
    "0x8c5be1e5ebec7d5bd14f71427d1e84f3dd0314c0f7b2291e5b200ac8c7c3b925": "Approval",
}

BYADDR = {v.lower(): k for k, v in ADDRESSES.items()}


def rpc(url, method, params, rid=1):
    body = json.dumps({"jsonrpc": "2.0", "id": rid, "method": method, "params": params}).encode()
    req = urllib.request.Request(
        url, data=body, headers={"content-type": "application/json", "User-Agent": "Mozilla/5.0"}
    )
    with urllib.request.urlopen(req, timeout=45) as r:
        out = json.load(r)
    if "error" in out:
        raise RuntimeError(out["error"])
    return out["result"]


def get_logs(frm, to, addrs, topics=None):
    errs = []
    flt = {"fromBlock": hex(frm), "toBlock": hex(to), "address": addrs}
    if topics is not None:
        flt["topics"] = topics
    for url in RPCS:
        for attempt in range(2):
            try:
                return url, rpc(url, "eth_getLogs", [flt])
            except Exception as e:  # noqa: BLE001 - fall through to next endpoint
                errs.append(f"{url}#{attempt}: {e}")
    raise RuntimeError(" | ".join(errs))


def addr_batches(n=10):
    items = list(ADDRESSES.values())
    for i in range(0, len(items), n):
        yield items[i : i + n]


def pad(addr):
    return "0x" + addr.lower().replace("0x", "").rjust(64, "0")


TRANSFER = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
UNDERLYING = {
    "USDC": "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48",
    "USDT": "0xdAC17F958D2ee523a2206206994597C13D831ec7",
    "stETH": "0xae7ab96520DE3A18E5e111B5EaAb095312D7fE84",
    "weETH": "0xCd5fE23C85820F7B72D0926FC9b05b43E359b7ee",
}
TREASURIES = [ADDRESSES["treasEth"], ADDRESSES["treasWeEth"], ADDRESSES["treasUsdc"], ADDRESSES["treasUsdt"]]
AMVAULTS = [
    "0xB8a451107A9f87FDe481D4D686247D6e43Ed715e",  # stETH Fusion vault
    "0x087b40429637F5366175b1c9379613b01d00a860",  # weETH
    "0x43Ee0243eA8CF02f7087d8B16C8D2007CC9c7cA2",  # USDC
    "0xAbAb980f0eCB232D52f422C6B68D25C3d0c18E3e",  # USDT
]


def flow_census(to, span):
    """Underlying-token Transfer logs touching any treasury or AM vault (in + out).

    Server-side topic filtering keeps the payload small on high-volume tokens
    (an unfiltered 5000-block USDC getLogs returns ~360k logs).
    """
    frm = max(0, to - span)
    actors = TREASURIES + AMVAULTS
    padded = [pad(a) for a in actors]
    print(f"# treasury/AM FLOW census window=[{frm}..{to}] tokens={len(UNDERLYING)} actors={len(actors)}")
    grand = 0
    for name, tok in UNDERLYING.items():
        for label, topics in (("IN  (to=actor)", [TRANSFER, None, padded]), ("OUT (from=actor)", [TRANSFER, padded, None])):
            try:
                _, logs = get_logs(frm, to, [tok], topics=topics)
                grand += len(logs)
                print(f"   {name:6s} {label:16s} logs={len(logs)}")
                for h in logs[:5]:
                    print("      ", h["transactionHash"], "0x" + h["topics"][1][-40:], "->", "0x" + h["topics"][2][-40:])
            except Exception as e:  # noqa: BLE001
                print(f"   {name:6s} {label:16s} QUERY FAIL: {str(e)[:140]}")
    print(f"# flow total hits={grand}")
    if grand == 0:
        print("RESULT: ZERO treasury/AM token flows in window")


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "flow":
        to = int(sys.argv[2]) if len(sys.argv) > 2 else int(rpc(RPCS[0], "eth_blockNumber", []), 16)
        span = int(sys.argv[3]) if len(sys.argv) > 3 else 5000
        flow_census(to, span)
        return
    to = int(sys.argv[1]) if len(sys.argv) > 1 else int(rpc(RPCS[0], "eth_blockNumber", []), 16)
    span = int(sys.argv[2]) if len(sys.argv) > 2 else 10000
    chunk = int(sys.argv[3]) if len(sys.argv) > 3 else 1000
    frm = max(0, to - span)
    print(f"# log activity census addresses={len(ADDRESSES)} window=[{frm}..{to}] span={span} chunk={chunk}")

    total = 0
    per_addr = {}
    per_topic = {}
    t0 = time.time()
    blk = frm
    while blk <= to:
        hi = min(blk + chunk - 1, to)
        try:
            url = None
            logs = []
            for addrs in addr_batches(10):
                url, part = get_logs(blk, hi, addrs)
                logs.extend(part)
        except Exception as e:  # noqa: BLE001
            print(f"  CHUNK FAIL {blk}..{hi}: {e}")
            blk = hi + 1
            continue
        for lg in logs:
            total += 1
            a = lg["address"].lower()
            per_addr[BYADDR.get(a, a)] = per_addr.get(BYADDR.get(a, a), 0) + 1
            t = lg["topics"][0].lower() if lg["topics"] else "0x"
            per_topic[t] = per_topic.get(t, 0) + 1
        blk = hi + 1
    print(f"# total_logs={total} elapsed={time.time()-t0:.1f}s")
    print("# per_address:")
    for k in sorted(per_addr):
        print(f"   {k:12s} {per_addr[k]}")
    print("# per_topic0:")
    for t in sorted(per_topic, key=lambda x: -per_topic[x]):
        print(f"   {t} {KNOWN_TOPICS.get(t, '?')}  x{per_topic[t]}")
    if total == 0:
        print("RESULT: ZERO logs in window (no in-scope activity)")


if __name__ == "__main__":
    main()
