#!/usr/bin/env python3
"""S23 / swap pause census - which swap entry points are live on the router right now.

Read-only: eth_getStorageAt only (RouterFunctionPaused mapping, slot 1000005).
No transaction, no fork.

Slot math (StorageLibBaseV1): RouterFunctionPaused = StorageId 5 + 1000000.
mapping(bytes4 => uint256) => value at keccak256(bytes32(bytes4-left-aligned) ++ uint256(slot)).

usage: python3 swap-pause-census.py [block]
"""
import json, os, sys, urllib.request
from Crypto.Hash import keccak

RPC = os.environ.get("RPC", "https://eth.drpc.org")
ROUTER = "0x16d104009964e694761C0bf09d7Be49B7E3C26fd"
PAUSED_SLOT = 1000005

RI = "(uint256,uint256,uint256,int256,uint256,uint256,uint256,bytes)"
RI2 = f"({RI},{RI})"

ENTRIES = [
    "openSwapPayFixed28daysStEth(address,address,uint256,uint256,uint256,%s)" % RI,
    "openSwapReceiveFixed28daysStEth(address,address,uint256,uint256,uint256,%s)" % RI,
    "openSwapPayFixed28daysUsdc(address,uint256,uint256,uint256,%s)" % RI,
    "openSwapPayFixed28daysUsdt(address,uint256,uint256,uint256,%s)" % RI,
    "closeSwapsStEth(address,uint256[],uint256[],%s)" % RI2,
    "emergencyCloseSwapsStEth(address,uint256[],uint256[],%s)" % RI2,
    "closeSwapsUsdc(address,uint256[],uint256[],%s)" % RI2,
    "closeSwapsUsdt(address,uint256[],uint256[],%s)" % RI2,
    "emergencyCloseSwapsUsdc(address,uint256[],uint256[],%s)" % RI2,
    "emergencyCloseSwapsUsdt(address,uint256[],uint256[],%s)" % RI2,
]


def keccak_hex(data: bytes) -> bytes:
    h = keccak.new(digest_bits=256)
    h.update(data)
    return h.digest()


def sel(sig):
    return keccak_hex(sig.encode())[:4].hex()


def rpc(method, params):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    req = urllib.request.Request(RPC, body, {"content-type": "application/json",
                                            "user-agent": "curl/8.5.0"})
    with urllib.request.urlopen(req, timeout=90) as r:
        out = json.loads(r.read())
    if "error" in out:
        raise RuntimeError(f"{method}: {out['error']}")
    return out["result"]


def pause_slot(sig_hex: str) -> str:
    key = bytes.fromhex(sig_hex).ljust(32, b"\x00") + PAUSED_SLOT.to_bytes(32, "big")
    return "0x" + keccak_hex(key).hex()


def main():
    block = sys.argv[1] if len(sys.argv) > 1 else "latest"
    print("# block={} rpc={} router={} pauseSlot={}".format(block, RPC, ROUTER, PAUSED_SLOT))
    for sig in ENTRIES:
        s = sel(sig)
        raw = rpc("eth_getStorageAt", [ROUTER, pause_slot(s), block])
        paused = int(raw, 16) if raw != "0x" else 0
        print(f"0x{s}  paused={paused}  {sig}")


if __name__ == "__main__":
    main()
