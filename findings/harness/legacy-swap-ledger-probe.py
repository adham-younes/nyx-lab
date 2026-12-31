#!/usr/bin/env python3
"""Probe the two ABI functions that no written finding has ever named.

`coverage-matrix.py` (S127) finds exactly two distinct functions across the 12 in-scope
contracts whose name appears nowhere in the corpus: the legacy AmmStorage getters
`getLastOpenedSwap(uint8,uint256)` (0x66a40a53) and `getSwapsPayFixed(address,uint256,uint256)`
(0x282ecbf0). Both are views, so neither can move value - but an unexercised getter is an
unverified description of state, and the swap ledger it exposes is the same ledger the event
census (S59/S83) reconstructed. This harness reads both, at head and at an archive pin where
swaps were open, and prints the raw returndata.

Read-only: eth_call only. No transaction, no fork, no gate.
Every read targets the PROXY: an implementation address answers from its own empty storage, so
a probe aimed at the impl returns a well-formed struct of zeros that means nothing (measured
in this harness's first pass - see S127 §3).

    RPC=https://eth.drpc.org python3 findings/harness/legacy-swap-ledger-probe.py head
    RPC=https://eth.drpc.org python3 findings/harness/legacy-swap-ledger-probe.py 16750000
"""
import json
import os
import sys
import urllib.request

RPC = os.environ.get("RPC", "https://eth.drpc.org")
UA = {"content-type": "application/json", "user-agent": "nyx/1.0 (+read-only)"}

# Call the PROXY, never the implementation: an impl answers from its own (empty) storage.
POOLS = [
    ("stETH", "0x08a8Ec037DF2e54194B397cd7c761631440197c6", "0x63395EDAF74a80aa1155dB7Cd9BBA976a88DeE4E"),
    ("weETH", "0x77Fe3a8E8d1d73Df54Ca07674Bf1bD6C5841e3B5", "0xcC2fF2D38666723ea56c122097F6215B90d74196"),
    ("USDC", "0xB3d1c1aB4D30800162da40eb18B3024154924bA5", "0x137000352B4ed784e8fa8815d225c713AB2e7Dc9"),
    ("USDT", "0x364f116352EB95033D73822bA81257B8c1f5B1CE", "0x28BC58e600eF718B9E97d294098abecb8c96b687"),
]

SEL_LAST = "66a40a53"  # getLastOpenedSwap(uint8,uint256)
SEL_SWAPS_PF = "282ecbf0"  # getSwapsPayFixed(address,uint256,uint256)


def rpc(method, params):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    req = urllib.request.Request(RPC, data=body, headers=UA)
    with urllib.request.urlopen(req, timeout=60) as r:
        out = json.loads(r.read())
    if "error" in out:
        raise RuntimeError(str(out["error"]))
    return out["result"]


def word(x):
    return f"{x:064x}"


def call(to, data, block):
    try:
        return rpc("eth_call", [{"to": to, "data": "0x" + data}, hex(block)]), None
    except Exception as e:  # noqa: BLE001
        return None, str(e)[:160]


def show(tag, ret, err):
    if err:
        print(f"  {tag:44s} REVERT/ERR {err}")
        return
    if ret in (None, "0x"):
        print(f"  {tag:44s} empty 0x")
        return
    body = ret[2:]
    words = [body[i : i + 64] for i in range(0, len(body), 64)]
    head = " ".join(str(int(w, 16)) for w in words[:4])
    print(f"  {tag:44s} bytes={len(body)//2} words[0:4]={head}")


def main():
    arg = sys.argv[1] if len(sys.argv) > 1 else "head"
    head = int(rpc("eth_blockNumber", []), 16)
    block = head if arg == "head" else int(arg)
    print(f"# legacy-swap-ledger-probe rpc={RPC} head={head} pin={block} ({hex(block)})")
    if block != head:
        got = int(rpc("eth_getBlockByNumber", [hex(block), False])["number"], 16)
        print(f"# pin confirmed: eth_getBlockByNumber({hex(block)}).number = {got}")

    for name, storage, account in POOLS:
        print(f"\n{name} storage={storage} account={account}")
        for stype in (0, 1):
            for direction in (0, 1):
                data = SEL_LAST + word(stype) + word(direction)
                ret, err = call(storage, data, block)
                show(f"getLastOpenedSwap({stype},{direction})", ret, err)
        ret, err = call(storage, SEL_LAST + word(0) + word(0), block)
        last = int(ret[2:66], 16) if ret and ret != "0x" and len(ret) >= 66 else None
        print(f"  last_opened_swap(0,0) = {last}")
        if last:
            lo = max(0, last - 2)
            data = SEL_SWAPS_PF + word(int(account, 16)) + word(lo) + word(last)
            ret, err = call(storage, data, block)
            show(f"getSwapsPayFixed(treasury,{lo},{last})", ret, err)


if __name__ == "__main__":
    main()
