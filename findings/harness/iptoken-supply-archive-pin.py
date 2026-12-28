#!/usr/bin/env python3
"""Pin an ipToken's totalSupply at several blocks and list its Transfer/Mint/Burn logs.

Read-only: eth_call + eth_getLogs. No transaction, no fork, no gate op.

  python3 iptoken-supply-archive-pin.py supply <token> <block>[,<block>...]
  python3 iptoken-supply-archive-pin.py logs <token> <fromBlock> <toBlock>

Head RPC  : ethereum-rpc.publicnode.com
Archive   : gateway.tenderly.co/public/mainnet   (serves historical eth_call)
Logs      : rpc.mevblocker.io                   (10,000-block windows)
"""
import json
import sys
import time
import urllib.request

from Crypto.Hash import keccak

HEAD = "https://ethereum-rpc.publicnode.com"
ARCHIVE = "https://gateway.tenderly.co/public/mainnet"
LOGS = "https://rpc.mevblocker.io"

TOTAL_SUPPLY = "0x18160ddd"
TOPICS = [
    "0x" + keccak.new(digest_bits=256, data=s.encode()).hexdigest()
    for s in ("Transfer(address,address,uint256)",
              "Mint(address,uint256)",
              "Burn(address,uint256)")
]


def rpc(url, method, params, tries=4):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    for i in range(tries):
        try:
            req = urllib.request.Request(url, body, {"content-type": "application/json"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)
        except Exception as e:  # noqa: BLE001 - retry any transport error
            if i == tries - 1:
                return {"error": {"message": f"{type(e).__name__}: {e}"}}
            time.sleep(1.5 * (i + 1))


def cmd_supply(token, blocks):
    print(f"token {token}  totalSupply()")
    for b in blocks:
        # JSON-RPC block params are hex quantities: "26675318" would be read as 0x26675318.
        if b not in ("latest",):
            b = hex(int(b))
        url = HEAD if b == "latest" else ARCHIVE
        r = rpc(url, "eth_call", [{"to": token, "data": TOTAL_SUPPLY}, b])
        if "result" in r:
            v = int(r["result"], 16)
            print(f"  block {b:>10}  {v:>24}  ({v/1e18:.18f})  [{url.split('/')[2]}]")
        else:
            print(f"  block {b:>10}  REVERT/ERR {r['error']}  [{url.split('/')[2]}]")


def cmd_logs(token, lo, hi, span=10000):
    lo, hi = int(lo), int(hi)
    start = lo
    total = 0
    print(f"token {token}  logs in [{lo}..{hi}]  topics={TOPICS}")
    while start <= hi:
        end = min(start + span - 1, hi)
        r = rpc(LOGS, "eth_getLogs", [{
            "address": token, "fromBlock": hex(start), "toBlock": hex(end),
            "topics": [TOPICS],
        }])
        if "result" not in r:
            print(f"  window {start}-{end} FAIL {r['error']}")
            return
        rows = r["result"]
        total += len(rows)
        print(f"  window {start}-{end}: {len(rows)} logs")
        names = {TOPICS[0]: "Transfer", TOPICS[1]: "Mint", TOPICS[2]: "Burn"}
        for lg in rows:
            t0 = lg["topics"][0]
            who = lg["topics"][1][-40:] if len(lg["topics"]) > 1 else "-"
            val = int(lg["data"], 16) if len(lg["data"]) > 2 else None
            print(f"    {lg['blockNumber']} {lg['transactionHash']} {names.get(t0, t0[:10])}"
                  f" who=0x{who} val={val}")
        start = end + 1
    print(f"total {total} logs")


if __name__ == "__main__":
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    if sys.argv[1] == "supply":
        cmd_supply(sys.argv[2], sys.argv[3].split(","))
    elif sys.argv[1] == "logs":
        cmd_logs(sys.argv[2], sys.argv[3], sys.argv[4])
    else:
        raise SystemExit(__doc__)
