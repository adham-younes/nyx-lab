#!/usr/bin/env python3
"""S76: identify the transaction behind the stETH rate-identity RESET (M-256 UNKNOWN).

M-256 (S75) found the divergence `supply*rate/1e18 - GLPB` is a sawtooth that returns
to identity (~tens of wei) at blocks 24,598,990 and 24,850,990, but never established
WHAT writes the accrual at those blocks. This probe pulls the full block at a reset
block and flags every tx that targets an in-scope stETH object or the pools service,
printing selector + decoded event topics so the write path can be named.

Read-only: eth_blockNumber / eth_getBlockByNumber / eth_getTransactionReceipt / eth_call.
No transaction, no fork, no gate op.

  RPC=https://eth.drpc.org python3 era-reset-tx.py <block> [<block> ...]
"""
import json
import os
import sys
import time
import urllib.request

RPC = os.environ.get("RPC", "https://eth.drpc.org")

ROUTER = "0x16d104009964e694761C0bf09d7Be49B7E3C26fd"
STETH = "0xae7ab96520DE3A18E5e111B5EaAb095312D7fE84"
IPSTETH = "0xc40431b6C510AeB45Fbb5e21E40D49F12b0c1F0c"
ST_TRE = "0x63395EDAF74a80aa1155dB7Cd9BBA976a88DeE4E"
ST_STORE = "0x08a8Ec037DF2e54194B397cd7c761631440197c6"
ST_AM = "0xB8a451107A9f87FDe481D4D686247D6e43Ed715e"
POOLS_STETH = "0xcd96BA8995E6e0146df363b80e6f1F2B93fbEbBc"

WATCH = {
    ROUTER.lower(): "ROUTER",
    STETH.lower(): "stETH",
    IPSTETH.lower(): "ipstETH",
    ST_TRE.lower(): "ST_TREASURY",
    ST_STORE.lower(): "ST_STORAGE",
    ST_AM.lower(): "ST_AM(fusion)",
    POOLS_STETH.lower(): "POOLS_SERVICE_STETH",
}

# selector -> name for the write/accrual entrypoints we expect to see
SELECTORS = {
    "0x": "plain transfer",
}


def rpc(method, params, tries=4):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method,
                       "params": params}).encode()
    req = urllib.request.Request(RPC, body, {"content-type": "application/json",
                                             "user-agent": "nyx-readonly/1.0"})
    last = None
    for a in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)
        except Exception as e:
            last = e
            time.sleep(1.5 * (a + 1))
    return {"error": {"message": str(last)}}


def head():
    r = rpc("eth_blockNumber", [])
    return int(r["result"], 16) if "result" in r else None


def block(b):
    return rpc("eth_getBlockByNumber", [hex(b), True])


def receipt(h):
    return rpc("eth_getTransactionReceipt", [h])


def main(blocks):
    h = head()
    print(f"RPC={RPC}  head={h} ({hex(h)})")
    for b in blocks:
        r = block(b)
        if "result" not in r or not r["result"]:
            print(f"\n=== block {b} === NO RESULT: {r.get('error')}")
            continue
        blk = r["result"]
        print(f"\n=== block {b} ({hex(b)}) hash={blk['hash']} ts={int(blk['timestamp'],16)} "
              f"txs={len(blk['transactions'])}")
        for tx in blk["transactions"]:
            to = (tx.get("to") or "").lower()
            inp = tx.get("input") or "0x"
            sel = inp[:10]
            name = WATCH.get(to)
            if name is None:
                continue
            print(f"  TX {tx['hash']}")
            print(f"     from={tx['from']} to={name}({to}) value={int(tx['value'],16)} "
                  f"selector={sel} nonce={int(tx['nonce'],16)}")
            if len(inp) > 10:
                print(f"     calldata={inp[:202]}{'...' if len(inp) > 202 else ''}")
            rc = receipt(tx["hash"])
            if "result" in rc and rc["result"]:
                for lg in rc["result"].get("logs", []):
                    topics = lg.get("topics", [])
                    addr = lg["address"].lower()
                    tag = WATCH.get(addr, addr)
                    print(f"       log addr={tag} topic0={topics[0] if topics else ''} "
                          f"n_topics={len(topics)}")


if __name__ == "__main__":
    args = [int(x) for x in sys.argv[1:]] or [24598990, 24850990]
    main(args)
