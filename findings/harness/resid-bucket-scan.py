#!/usr/bin/env python3
"""s21_resid_bucket_scan: try to NAME the 25-token `resid` (S44/M-160) by reading raw
storage words of the in-scope legacy AmmStorage / AmmTreasury proxies at an archive pin.

Hypothesis under test, HYPOTHESIS (a) of M-160: "the live treasury/developer bucket exceeds
the settled copy by an amount that settles in 25-token steps". Falsifiable prediction:
some raw storage word of an in-scope contract equals the resid (in wad), or differs from
the settled bucket word by exactly the resid.

READ-ONLY: eth_getStorageAt / eth_call only. No transaction, no fork, no gate operation.

usage: python3 resid-bucket-scan.py PIN SLOTS [--rpc URL]
"""
import json
import os
import sys
import time
import urllib.request

RPC = "https://eth.drpc.org"
TARGETS = {
    "storageUsdc": "0xB3d1c1aB4D30800162da40eb18B3024154924ba5",
    "treasuryUsdc": "0x137000352B4ed784e8fa8815d225c713AB2e7Dc9",
    "storageUsdt": "0x364f116352EB95033D73822bA81257B8c1f5B1CE",
    "treasuryUsdt": "0x28BC58e600eF718B9E97d294098abecb8c96b687",
}


def rpc(method, params, timeout=25):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    req = urllib.request.Request(RPC, data=body,
                                 headers={"content-type": "application/json",
                                          "user-agent": "nyx-readonly/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        out = json.loads(r.read())
    if "error" in out:
        raise RuntimeError(f"{method} {str(out['error'])[:200]}")
    time.sleep(0.1)
    return out["result"]


def wad(raw):
    return int(raw, 16) if raw and raw != "0x" else 0


def main():
    global RPC
    args = [a for a in sys.argv[1:]]
    if "--rpc" in args:
        i = args.index("--rpc")
        RPC = args[i + 1]
        del args[i:i + 2]
    pin, slots = int(args[0]), int(args[1])
    known = json.loads(os.environ.get("KNOWN", "{}"))  # name -> decimal wad
    tol = int(os.environ.get("TOL", "0"))
    print(f"# rpc={RPC} pin={pin} slots=0..{slots - 1} known={list(known)} tol={tol}")
    for label, addr in TARGETS.items():
        print(f"\n## {label} {addr}")
        for i in range(slots):
            raw = rpc("eth_getStorageAt", [addr, hex(i), hex(pin)])
            v = wad(raw)
            if v == 0:
                continue
            hits = [n for n, t in known.items() if abs(v - t) <= tol]
            tag = f"  <== {','.join(hits)}" if hits else ""
            print(f"  slot {i:>3}: {v}{tag}")

    with open(os.devnull, "w"):
        pass


if __name__ == "__main__":
    main()
