#!/usr/bin/env python3
"""Deep-range log census for the 12 in-scope IPOR addresses.

Read-only eth_getLogs against an ARCHIVE-capable keyless endpoint
(rpc.mevblocker.io: 10,000-block range, 10,000-result cap, depth >= 2e6 blocks).
This closes the M-008 "no archive RPC" blocker for the activity census only.

Usage:
  python3 archive-activity-census.py <head_block> <depth_blocks>   # census any-topic
  python3 archive-activity-census.py               # default head, 100000 depth
"""
import json, sys, time, urllib.request

RPC = "https://rpc.mevblocker.io"

IN_SCOPE = [
    "0x16d104009964e694761C0bf09d7Be49B7E3C26fd",  # router
    "0x63395EDAF74a80aa1155dB7Cd9BBA976a88DeE4E",  # treasury stETH
    "0xcC2fF2D38666723ea56c122097F6215B90d74196",  # treasury weETH
    "0x137000352B4ed784e8fa8815d225c713AB2e7Dc9",  # treasury USDC
    "0x28BC58e600eF718B9E97d294098abecb8c96b687",  # treasury USDT
    "0xB3d1c1aB4D30800162da40eb18B3024154924ba5",  # storage USDC
    "0x364f116352EB95033D73822bA81257B8c1f5B1CE",  # storage USDT
    "0x77Fe3a8E8d1d73Df54Ca07674Bf1bD6C5841e3b5",  # storage weETH
    "0x7c0e72f431FD69560D951e4C04A4de3657621a88",  # ipUSDC
    "0x9Bd2177027edEE300DC9F1fb88F24DB6e5e1edC6",  # ipUSDT
    "0xaC5B04988BC71bEE96f8D93040777Db3ef166125",  # ipweETH
    "0xc40431b6C510AeB45Fbb5e21E40D49F12b0c1F0c",  # ipstETH
]
USDC = "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48"
TRANSFER = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"


def post(payload, t=25):
    req = urllib.request.Request(
        RPC, data=json.dumps(payload).encode(),
        headers={"content-type": "application/json", "User-Agent": "Mozilla/5.0"},
    )
    with urllib.request.urlopen(req, timeout=t) as f:
        return json.load(f)


def call(method, params):
    return post({"jsonrpc": "2.0", "id": 1, "method": method, "params": params})


def get_logs(frm, to, addrs, topics=None):
    flt = {"fromBlock": hex(frm), "toBlock": hex(to), "address": addrs}
    if topics:
        flt["topics"] = topics
    return call("eth_getLogs", [flt])


def main():
    if len(sys.argv) >= 3:
        head, depth = int(sys.argv[1]), int(sys.argv[2])
    else:
        head = int(call("eth_blockNumber", [])["result"], 16)
        depth = 100000
    start = head - depth
    print(f"head={head} census_start={start} depth={depth} rpc={RPC}")

    # positive control: USDC Transfer in a 100-block recent window
    c = get_logs(head - 100, head, USDC, [TRANSFER])
    n = -1 if "error" in c else len(c["result"])
    print(f"POSITIVE-CONTROL USDC transfers [{head-100},{head}]: "
          + (f"ERR {c['error']}" if "error" in c else f"logs={n}"))

    total = 0
    step = 10000
    frm = start
    while frm <= head:
        to = min(frm + step - 1, head)
        r = get_logs(frm, to, IN_SCOPE)
        if "error" in r:
            print(f"WINDOW {frm}..{to} ERR {str(r['error'])[:160]}")
            frm = to + 1
            time.sleep(0.4)
            continue
        logs = r["result"]
        total += len(logs)
        print(f"WINDOW {frm}..{to} logs={len(logs)}")
        for lg in logs:
            print("   ", lg["address"], lg["transactionHash"],
                  lg["topics"][0] if lg["topics"] else "0x", "blk", int(lg["blockNumber"], 16))
        frm = to + 1
        time.sleep(0.35)
    print(f"TOTAL in-scope logs [{start},{head}] = {total}")


if __name__ == "__main__":
    main()
