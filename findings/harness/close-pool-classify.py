#!/usr/bin/env python3
"""Pool classification of the 13 CloseSwap events (S79).

S77/S78 built a 13-close sample from `eth_getLogs(address=ROUTER, topic0=CloseSwap)`. That filter is
POOL-AGNOSTIC: the router emits the same CloseSwap topic for every AMM. This harness reads each close
tx's calldata and decodes the inner entry-point selector (unwrapping batchExecutor when present), so
every close can be attributed to stETH / USDC / USDT / weETH before any rate claim is made.

Read-only: eth_getLogs / eth_getTransactionByHash. No transaction, no fork, no gate op.

  NYX_RPC=https://eth.drpc.org NYX_LOGS=https://rpc.mevblocker.io python3 close-pool-classify.py
"""
import json
import os
import time
import urllib.request

from Crypto.Hash import keccak

RPC = os.environ.get("NYX_RPC", "https://eth.drpc.org")
LOGS = os.environ.get("NYX_LOGS", "https://rpc.mevblocker.io")
ROUTER = "0x16d104009964e694761C0bf09d7Be49B7E3C26fd"

BLOCKS = [23966779, 24066887, 24066893, 24067059, 24167252, 24178163, 24276406,
          24439473, 24448850, 24598197, 24820225, 24848437, 24848568]


def sel(sig):
    return "0x" + keccak.new(digest_bits=256, data=sig.encode()).hexdigest()[:8]


TUPLE = "((uint256,uint256,uint256,int256,uint256,uint256,uint256,bytes)," \
        "(uint256,uint256,uint256,int256,uint256,uint256,uint256,bytes))"
NAMES = {}
for pool in ("StEth", "Usdc", "Usdt", "WeEth", "Dai"):
    NAMES[sel(f"closeSwaps{pool}(address,uint256[],uint256[],{TUPLE})")] = f"closeSwaps{pool}"
    NAMES[sel(f"emergencyCloseSwaps{pool}(address,uint256[],uint256[],{TUPLE})")] = f"emergencyCloseSwaps{pool}"
NAMES["0x8adc2cfd"] = "batchExecutor(bytes[])"
CLOSE_TOPIC = "0x" + keccak.new(digest_bits=256,
                                data=b"CloseSwap(uint256,address,uint256,address,uint256,uint256)").hexdigest()


def rpc(ep, method, params, tries=4):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    req = urllib.request.Request(ep, body, {"content-type": "application/json",
                                            "user-agent": "nyx-readonly/1.0"})
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                res = json.load(r)
            if "result" not in res:
                raise RuntimeError(res.get("error"))
            return res["result"]
        except Exception:
            if attempt == tries - 1:
                raise
            time.sleep(1.5 * (attempt + 1))


def unwrap_batch(data_hex):
    """batchExecutor(bytes[]) -> list of inner calldata hex strings."""
    body = bytes.fromhex(data_hex[10:])
    off = int.from_bytes(body[0:32], "big")          # offset of bytes[] within args
    n = int.from_bytes(body[off:off + 32], "big")    # array length
    base = off + 32                                   # start of the offset table
    out = []
    for i in range(n):
        eo = base + int.from_bytes(body[base + 32 * i:base + 32 * (i + 1)], "big")
        ln = int.from_bytes(body[eo:eo + 32], "big")
        out.append("0x" + body[eo + 32:eo + 32 + ln].hex())
    return out


def classify(data_hex):
    outer = data_hex[:10]
    if outer == "0x8adc2cfd":
        return [NAMES.get(c[:10], c[:10]) for c in unwrap_batch(data_hex)], "batchExecutor"
    return [NAMES.get(outer, outer)], NAMES.get(outer, "unknown")


print(f"closeSwap topic0 = {CLOSE_TOPIC}")
print(f"selectors: " + ", ".join(f"{k}={v}" for k, v in NAMES.items() if v != "batchExecutor(bytes[])"))
print()
for blk in BLOCKS:
    logs = rpc(LOGS, "eth_getLogs", [{"address": ROUTER, "topics": [CLOSE_TOPIC],
                                     "fromBlock": hex(blk), "toBlock": hex(blk)}])
    if not logs:
        print(f"{blk}  NO CloseSwap log (filter dead at this block?)")
        continue
    for lg in logs:
        txh = lg["transactionHash"]
        tx = rpc(RPC, "eth_getTransactionByHash", [txh])
        inner, outer_name = classify(tx["input"])
        swap_id = int(lg["topics"][1], 16) if len(lg["topics"]) > 1 else None
        print(f"{blk}  swap={swap_id}  tx={txh[:12]}  outer={outer_name:12s} "
              f"inner={inner}  calldata={len(tx['input'])//2-1}B  topics={len(lg['topics'])}  "
              f"data_words={len(lg['data'])//64}")
