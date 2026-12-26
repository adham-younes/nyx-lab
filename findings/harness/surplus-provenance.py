#!/usr/bin/env python3
"""S39 / s13_surplus_provenance: is the legacy USDC/USDT surplus a call-accrued flow
or a once-born stock?

READ-ONLY: eth_call + eth_getBlockByNumber only (archive state via drpc). No transaction,
no fork, no gate operation.

Surplus identity (M-090 / S17):
    surplus = asset.balanceOf(treasury) + am.maxWithdraw(treasury) - LP_accrued
    LP_accrued = router.getIpTokenExchangeRate(asset) * ipToken.totalSupply() / 1e18 / 1e12
    LP_alt     = sum(storage.getBalance()[0:5])   (collatPF, collatRF, pubFee, treasuryBucket, liqDeposits)

Predicate P1: if surplus is a per-call accrual it must MOVE across a ladder of pins that span
the pool's active life (2023-04-05 deployment -> head). If it is a once-born stock it stays
constant (to the wei) at every pin, and its birth block can be bisected afterwards.

usage: python3 surplus-provenance.py [--rpc URL] [pin pin ...]
"""
import importlib.util
import json
import os
import sys
import time
import urllib.error
import urllib.request

_here = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("nav", os.path.join(_here, "pools-am-nav-probe.py"))
nav = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(nav)
keccak256, sel = nav.keccak256, nav.sel

ROUTER = "0x16d104009964e694761C0bf09d7Be49B7E3C26fd"
POOLS = {
    "USDC": dict(asset="0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48", dec=6,
                 ip="0x7c0e72f431FD69560D951e4C04A4de3657621a88",
                 treasury="0x137000352B4ed784e8fa8815d225c713AB2e7Dc9",
                 storage="0xB3d1c1aB4D30800162da40eb18B3024154924ba5",
                 am="0x43Ee0243eA8CF02f7087d8B16C8D2007CC9c7cA2"),
    "USDT": dict(asset="0xdAC17F958D2ee523a2206206994597C13D831ec7", dec=6,
                 ip="0x9Bd2177027edEE300DC9F1fb88F24DB6e5e1edC6",
                 treasury="0x28BC58e600eF718B9E97d294098abecb8c96b687",
                 storage="0x364f116352EB95033D73822bA81257B8c1f5B1CE",
                 am="0xAbAb980f0eCB232D52f422C6B68D25C3d0c18E3e"),
}
LADDER = [17_100_000, 18_000_000, 19_000_000, 20_000_000, 21_000_000, 22_000_000,
          23_000_000, 24_000_000, 25_000_000, 26_000_000, 26_500_000, 26_700_000]

RPC = os.environ.get("RPC", "https://eth.drpc.org")
SEL = {s: sel(s).removeprefix("0x") for s in ("balanceOf(address)", "maxWithdraw(address)", "totalSupply()",
                           "getBalance()", "getIpTokenExchangeRate(address)")}


def word(n):
    return format(n, "064x")


def addr_word(a):
    return a.lower().replace("0x", "").rjust(64, "0")


def rpc(method, params, timeout=30):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    req = urllib.request.Request(RPC, data=body,
                                 headers={"content-type": "application/json",
                                          "user-agent": "nyx-readonly/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            out = json.loads(r.read())
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"{method} HTTP {e.code}: {e.read()[:200].decode(errors='replace')}") from None
    if "error" in out:
        raise RuntimeError(f"{method} {str(out['error'])[:200]}")
    time.sleep(0.15)
    return out["result"]


def call(to, data, block):
    return rpc("eth_call", [{"to": to, "data": "0x" + data}, hex(block)])


def as_int(hexstr):
    return int(hexstr, 16) if hexstr and hexstr not in ("0x", "0x0") else 0


def words(hexstr):
    h = hexstr[2:] if hexstr.startswith("0x") else hexstr
    return [h[i:i + 64] for i in range(0, len(h), 64)]


def pin(block):
    rows = {}
    ts = as_int(rpc("eth_getBlockByNumber", [hex(block), False])["timestamp"])
    for name, p in POOLS.items():
        flo = as_int(call(p["asset"], SEL["balanceOf(address)"] + addr_word(p["treasury"]), block))
        mw = as_int(call(p["am"], SEL["maxWithdraw(address)"] + addr_word(p["treasury"]), block))
        sup = as_int(call(p["ip"], SEL["totalSupply()"], block))
        rate = as_int(call(ROUTER, SEL["getIpTokenExchangeRate(address)"] + addr_word(p["asset"]), block))
        buckets = [int(x, 16) for x in words(call(p["storage"], SEL["getBalance()"], block))][:5]
        lp = rate * sup // 10 ** 18 // 10 ** 12
        rows[name] = dict(float=flo, am=mw, supply=sup, rate=rate, lp=lp,
                          buckets=buckets, lp_alt=sum(buckets), surplus=flo + mw - lp)
    return ts, rows


def main():
    args = sys.argv[1:]
    pins = [int(a) for a in args if a.isdigit()]
    if not pins:
        head = as_int(rpc("eth_blockNumber", []))
        pins = LADDER + [head]
    print(f"# rpc={RPC}  pins={pins}")
    out = {"rpc": RPC, "pins": []}
    prev = {}
    for b in pins:
        ts, rows = pin(b)
        out["pins"].append({"block": b, "timestamp": ts, "rows": rows})
        print(f"\n## block {b}  ts {time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(ts))}")
        for name, r in rows.items():
            pw = 10 ** 6
            d = r["surplus"] - prev.get(name, r["surplus"])
            print(f"   {name}: float={r['float']/pw:,.6f} am={r['am']/pw:,.6f} "
                  f"LP={r['lp']/pw:,.6f} surplus={r['surplus']/pw:,.6f} "
                  f"delta={d:+,} wei  LP_alt_sum_wei={r['lp_alt']} "
                  f"buckets={r['buckets']}")
            prev[name] = r["surplus"]
    print("\n# JSON-BEGIN")
    print(json.dumps(out))


if __name__ == "__main__":
    main()
