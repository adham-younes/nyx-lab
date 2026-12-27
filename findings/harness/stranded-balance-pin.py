#!/usr/bin/env python3
"""Stranded-value probe for the 12 in-scope contracts (S61 §4, repeatable).

  python3 stranded-balance-pin.py [block|latest]

Reads eth_getBalance and ERC20 balanceOf(stETH, weETH, USDC, USDT) for every
in-scope address. Read-only: eth_getBalance / eth_call only, no fork, no tx.
Baseline to compare against: S61 §4 (block 26,719,474) and S59.
"""
import json
import os
import sys
import urllib.request

RPC = os.environ.get("RPC", "https://ethereum-rpc.publicnode.com")

SCOPE = {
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
TOKENS = {
    "stETH": "0xae7ab96520DE3A18E5e111B5EaAb095312D7fE84",
    "weETH": "0xCd5fE23C85820F7B72D0926FC9b05b43E359b7ee",
    "USDC":  "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48",
    "USDT":  "0xdAC17F958D2ee523a2206206994597C13D831ec7",
}
BALANCE_OF = "0x70a08231"


def post(method, params):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    req = urllib.request.Request(RPC, body, {"content-type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        out = json.load(r)
    if "error" in out:
        raise RuntimeError(out["error"])
    return out["result"]


def main():
    arg = sys.argv[1] if len(sys.argv) > 1 else "latest"
    if arg == "latest":
        blk = post("eth_blockNumber", [])
    elif arg.startswith("0x"):
        blk = arg
    else:
        blk = hex(int(arg))
    print("# block={} ({}) rpc={}".format(blk, int(blk, 16), RPC))
    for name, addr in SCOPE.items():
        eth = post("eth_getBalance", [addr, blk])
        row = []
        for tname, taddr in TOKENS.items():
            data = BALANCE_OF + "0" * 24 + addr[2:].lower()
            v = int(post("eth_call", [{"to": taddr, "data": data}, blk]), 16)
            if v:
                row.append("{}={}".format(tname, v))
        print("{:<10} {}  ETH={}  {}".format(name, addr, int(eth, 16),
                                             " ".join(row) if row else "(no token dust)"))


if __name__ == "__main__":
    main()
