#!/usr/bin/env python3
"""s108: how much of the armed falsifier's exposure span is FLOW-FREE, measured without eth_getLogs.

The prereg falsifier (`steth-rebase-prereg.py`) freezes `pre_pin` and renders its verdict at the
due block. Its `CONFIRMED`/`FALSIFIED` branches require `shares SAME` across the WHOLE span
`(pre_pin, pin]`, and `FLOW_OR_BROKEN` is returned if the AM vault's share count moved anywhere in
it. The span is ~3,500 blocks, and S92/M-327 measured vault flow at 2.44 events / 24 h, so the
verdict can degrade to `FLOW_OR_BROKEN` for a reason that says nothing about `idle = shares*rate`.

`sharesOf(AM_VAULT)` moves iff stETH enters or leaves the vault (a deposit/withdraw/wrap), and it
does NOT move on a rebase (a rebase moves `balanceOf`, not shares). This probe scans a span for
share changes with `eth_call` only, so the flow census survives the log-provider outage that
S134/M-473 removed from the rebase date.

Read-only: eth_call only. No log call, no tx, no fork, no gate.

usage:
  RPC=https://eth.drpc.org python3 vault-flow-nologs.py span  <lo> <hi> [--step N]
  RPC=https://eth.drpc.org python3 vault-flow-nologs.py selftest
"""
import importlib.util
import json
import os
import sys
import time
import urllib.request

from Crypto.Hash import keccak

_here = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("navprobe", os.path.join(_here, "pools-am-nav-probe.py"))
nav = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(nav)
call, as_int, addr_word = nav.call, nav.as_int, nav.addr_word

RPC = os.environ.get("RPC", "https://eth.drpc.org")
nav.RPC = RPC

STETH = "0xae7ab96520DE3A18E5e111B5EaAb095312D7fE84"
AM_VAULT = "0xb8a451107a9f87fde481d4d686247d6e43ed715e"
# S118/M-422: the flow pair inside [26,744,000, 26,745,000] (positive control)
# S117: the rebase at 26,743,087 (balance steps, shares must not)
DUE_WINDOW = (26750228, 26750277)


def sel(sig):
    k = keccak.new(digest_bits=256)
    k.update(sig.encode())
    return "0x" + k.hexdigest()[:8]


def rpc(method, params, retries=5):
    body = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}
    for i in range(retries):
        req = urllib.request.Request(RPC, json.dumps(body).encode(),
                                     {"content-type": "application/json",
                                      "user-agent": "curl/8.5.0"})
        try:
            with urllib.request.urlopen(req, timeout=45) as r:
                return json.loads(r.read())
        except Exception:
            time.sleep(1.0 * (i + 1))
    return {"transport_error": "retries exhausted"}


def shares_at(blk):
    return as_int(call(STETH, sel("sharesOf(address)") + addr_word(AM_VAULT), blk))


def balance_at(blk):
    return as_int(call(STETH, sel("balanceOf(address)") + addr_word(AM_VAULT), blk))


def first_change(lo, hi, lo_val):
    """First block in (lo, hi] whose shares differ from lo_val. Requires shares(hi) != lo_val."""
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if shares_at(mid) == lo_val:
            lo = mid
        else:
            hi = mid
    return hi


def scan(lo, hi, step=25):
    """Block-exact list of share-change blocks in [lo, hi]."""
    changes = []
    b = lo
    prev_val = shares_at(b)
    while b < hi:
        nxt = min(b + step, hi)
        val = shares_at(nxt)
        if val != prev_val:
            while prev_val != val:
                c = first_change(b, nxt, prev_val)
                v = shares_at(c)
                changes.append((c, prev_val, v))
                prev_val, b = v, c
                if b == nxt:
                    break
        b = nxt
    return changes


def report(lo, hi, step):
    t0 = time.time()
    changes = scan(lo, hi, step)
    print(f"# vault {AM_VAULT} sharesOf over [{lo}, {hi}] step={step} rpc={RPC}")
    print(f"  shares(lo) = {shares_at(lo)}")
    print(f"  shares(hi) = {shares_at(hi)}")
    print(f"  change blocks = {len(changes)}")
    for c, a, b in changes:
        d = b - a
        print(f"    {c}  d_shares {d:+d}  ({a} -> {b})  d_balance {balance_at(c) - balance_at(c - 1):+d}")
    span = hi - lo
    if span > 0:
        per_k = 1000.0 * len(changes) / span
        print(f"  span {span} blocks, {per_k:.4f} flow events / 1,000 blocks, {time.time() - t0:.1f}s")
    return changes


def selftest():
    ok = True
    print("== control 1: positive span, must find the S118/M-422 flow pair in [26744000, 26744500]")
    c1 = report(26744000, 26744500, 25)
    blocks = [c for c, _, _ in c1]
    print(f"  change blocks {blocks}")
    if not any(26744300 <= b <= 26744320 for b in blocks) or not any(26744460 <= b <= 26744480 for b in blocks):
        print("  FAIL - the known inflow 26,744,308 / outflow 26,744,468 pair was not located")
        ok = False
    else:
        print("  PASS - both legs of the known pair located")

    print("\n== control 2: negative span, the rebase at 26,743,087 must NOT move shares")
    c2 = report(26743000, 26743200, 25)
    print(f"  change blocks {[c for c, _, _ in c2]}")
    if c2:
        print("  FAIL - a rebase moved the share count (confound not separated)")
        ok = False
    else:
        print("  PASS - shares bit-identical across a rebase while the balance steps")

    print("\n== control 3: block-exactness - the change block must be the flow block, not a neighbour")
    for c, a, b in c1:
        d = balance_at(c) - balance_at(c - 1)
        print(f"  {c}: d_balance {d:+d}  d_shares {b - a:+d}")
        if d == 0:
            print("  FAIL - shares moved in a block where the balance did not (impossible for a stETH flow)")
            ok = False
    print("\nSELFTEST PASS" if ok else "\nSELFTEST FAIL")
    return 0 if ok else 2


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 1
    cmd = argv[1]
    if cmd == "selftest":
        return selftest()
    if cmd == "span":
        lo, hi = int(argv[2]), int(argv[3])
        step = 25
        if "--step" in argv:
            step = int(argv[argv.index("--step") + 1])
        report(lo, hi, step)
        return 0
    print(__doc__)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
