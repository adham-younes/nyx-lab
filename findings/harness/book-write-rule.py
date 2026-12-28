#!/usr/bin/env python3
"""R-book test (S79): is the stETH rate numerator N written when the open-swap book empties?

S78/M-272.1 declared R-book untestable because getBalancesForOpenSwap() empty-reverted at every
close pin. That was a TARGET error: the getter lives on the AmmStorage (0x08a8Ec03...), not on the
AmmTreasury (0x63395EDA...), which has no such selector and therefore reverts with 0x at every block.
This harness reads the book from the storage and evaluates both readings of the rule.

  R-book-before : write  <=>  book(b-1) == (0,0,0,0)
  R-book-after  : write  <=>  book(b)   == (0,0,0,0)

Write labels come from the S78/M-268 identity band (gap in [0, supply/2e18] or [-small, 0)), not
from a dN threshold. Read-only eth_call at historical blocks. No transaction, no fork, no gate op.

  NYX_RPC=https://eth.drpc.org python3 book-write-rule.py [--control]
"""
import json
import os
import sys
import time
import urllib.request

from Crypto.Hash import keccak

RPC = os.environ.get("NYX_RPC", "https://eth.drpc.org")
STOR = "0x08a8Ec037DF2e54194B397cd7c761631440197c6"   # AmmStorageEthProxy (in scope)
TREAS = "0x63395EDAF74a80aa1155dB7Cd9BBA976a88DeE4E"  # AmmTreasuryEthProxy (no such selector)

# (block, swapId, write?) - write = tight identity band at the close block (S78/M-268)
CLOSES = [
    (23966779, "166", False), (24066887, "167", False), (24066893, "1375", False),
    (24067059, "168", True), (24167252, "461", False), (24178163, "1376+462", False),
    (24276406, "1377", False), (24439473, "1378", False), (24448850, "463", False),
    (24598197, "169", True), (24820225, "170", False), (24848437, "171", False),
    (24848568, "172", True),
]
SEL_BOOK = "0x6c2c986e"   # getBalancesForOpenSwap()
SEL_SUPPLY = "0x18160ddd"  # totalSupply()
IPSTETH = "0xc40431b6C510AeB45Fbb5e21E40D49F12b0c1F0c"


def call(to, data, blk, tries=4):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "eth_call",
                       "params": [{"to": to, "data": data}, hex(blk)]}).encode()
    req = urllib.request.Request(RPC, body, {"content-type": "application/json",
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


def book(blk):
    raw = call(STOR, SEL_BOOK, blk)
    if raw in ("0x", ""):
        return None
    words = [int(raw[2 + 64 * i: 2 + 64 * (i + 1)], 16) for i in range(4)]
    return words


def fmt(b):
    return "None" if b is None else "(" + ",".join(f"{w/1e18:g}" for w in b) + ")"


def main():
    rows = []
    for blk, swap, write in CLOSES:
        prev = book(blk - 1)
        post = book(blk)
        empty_prev = prev is not None and all(w == 0 for w in prev)
        empty_post = post is not None and all(w == 0 for w in post)
        rows.append((blk, swap, write, prev, post, empty_prev, empty_post))
        print(f"{blk} swap {swap:9s} write={str(write):5s} book(b-1)={fmt(prev):34s} "
              f"book(b)={fmt(post):34s} empty_before={empty_prev} empty_after={empty_post}", flush=True)

    # positive control: a non-close pin in the same era must show a NON-empty book (proves the
    # getter answers with live state, so the empty readings are state, not a dead call)
    if "--control" in sys.argv:
        for blk in (24726190, 26726702):
            print(f"control {blk} book={fmt(book(blk))}", flush=True)

    print("\n--- rule evaluation (n=%d, writes=%d) ---" % (len(rows), sum(r[2] for r in rows)))
    for name, idx in (("R-book-before", 5), ("R-book-after", 6)):
        tp = sum(1 for r in rows if r[2] and r[idx])
        fp = sum(1 for r in rows if not r[2] and r[idx])
        fn = sum(1 for r in rows if r[2] and not r[idx])
        tn = sum(1 for r in rows if not r[2] and not r[idx])
        verdict = "HOLDS" if fp == 0 and fn == 0 else "REFUTED"
        print(f"{name}: tp={tp} fp={fp} fn={fn} tn={tn} -> {verdict}  ({tp+tn}/{len(rows)})")
        for r in rows:
            if (r[2] and not r[idx]) or (not r[2] and r[idx]):
                print(f"    counterexample block {r[0]} swap {r[1]} write={r[2]} rule_fires={r[idx]}")

    # does any close leave the book non-empty, i.e. does the pool still carry swap risk afterwards?
    print("\nbook after each close:", ", ".join(f"{r[0]}:{fmt(r[4])}" for r in rows))


if __name__ == "__main__":
    main()
