#!/usr/bin/env python3
"""Reconcile a per-window mint/burn ledger (from iptoken-mintburn-ledger.py ledger)
against totalSupply() at one or more pins. Read-only.

Cumulative net (mints-burns) up to block N is compared to totalSupply(N).

Usage:
  python3 ledger-reconcile.py <windows.jsonl> <token> <pin1> [pin2 ...]
"""
import json, sys, urllib.request

RPCS = ["https://ethereum-rpc.publicnode.com", "https://rpc.mevblocker.io"]


def rpc_call(to, blk, timeout=45):
    data = "0x18160ddd"  # totalSupply()
    last = None
    for RPC in RPCS:
        body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "eth_call",
                           "params": [{"to": to, "data": data}, hex(blk) if isinstance(blk, int) else blk]}).encode()
        try:
            req = urllib.request.Request(RPC, data=body,
                                         headers={"content-type": "application/json", "User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=timeout) as f:
                r = json.load(f)
            if "result" in r:
                return int(r["result"], 16), RPC
            last = str(r)[:120]
        except Exception as e:
            last = f"{RPC}: {type(e).__name__}: {e}"
    raise RuntimeError(f"totalSupply@{blk} failed: {last}")


def main():
    path, token, pins = sys.argv[1], sys.argv[2], [int(x) for x in sys.argv[3:]]
    events = []
    errs = 0
    windows = 0
    with open(path) as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            rec = json.loads(line)
            if "error" in rec:
                errs += 1
                continue
            windows += 1
            events.extend(rec.get("events", []))
    events.sort(key=lambda e: e["blk"])
    print(f"windows={windows} error_windows={errs} events={len(events)}")
    for pin in pins:
        cum = 0
        mints = burns = 0
        for e in events:
            if e["blk"] > pin:
                break
            v = int(e["value"])
            if e["kind"] == "mint":
                mints += v
            elif e["kind"] == "burn":
                burns += v
        cum = mints - burns
        try:
            ts, src = rpc_call(token, pin)
            diff = ts - cum
            print(f"pin={pin} totalSupply={ts} cum_net={cum} diff={diff} "
                  f"mints={mints} burns={burns} src={src.split('//')[1].split('/')[0]}")
        except Exception as e:
            print(f"pin={pin} cum_net={cum} totalSupply=ERR {str(e)[:120]}")


if __name__ == "__main__":
    main()
