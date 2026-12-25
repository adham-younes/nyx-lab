#!/usr/bin/env python3
"""S22 controls: are the legacy deposit/redeem routes alive, and in what unit?

Read-only eth_call + debug_traceCall (callTracer).  No transaction.

- deposit of 1e6 units (1 USDC / 1 USDT) must pass the IPOR_304 cap check and
  stop later (token transferFrom), proving the pool is NOT at its cap;
- redeem of 1e6 units from an EOA without ipToken must produce a data-bearing
  revert (not the empty 249-gas ABI-decoder revert), proving the route is alive.

usage: python3 legacy-route-controls.py
"""
import json, os, urllib.request

RPC = os.environ.get("RPC", "https://eth.drpc.org")
ROUTER = "0x16d104009964e694761C0bf09d7Be49B7E3C26fd"
SEL = {"provideUsdc": "e8bd543f", "provideUsdt": "d800fe8f",
       "redeemUsdc": "4e854bd9", "redeemUsdt": "54653e97"}
CALLER = "0x00000000000000000000000000000000deadbeef"
BEN = "0x000000000000000000000000000000000000bEEF"
PINS = [26703288, 26704799]


def rpc(method, params):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    req = urllib.request.Request(RPC, body, {"content-type": "application/json",
                                            "user-agent": "curl/8.5.0"})
    with urllib.request.urlopen(req, timeout=90) as r:
        out = json.loads(r.read())
    if "error" in out:
        raise RuntimeError(out["error"])
    return out["result"]


def data(sel, addr, amount):
    return "0x" + SEL[sel] + addr[2:].lower().rjust(64, "0") + hex(amount)[2:].rjust(64, "0")


def decode_err(msg):
    """Extract the ASCII reason from an Error(string) payload."""
    if not isinstance(msg, str):
        return msg
    if "data': '0x08c379a0" in msg or 'data": "0x08c379a0' in msg:
        i = msg.find("08c379a0")
        raw = msg[i:]
        try:
            return bytes.fromhex(raw[8 + 64:]).rstrip(b"\x00").decode()
        except Exception:  # noqa: BLE001
            return raw[:80]
    return msg


def leaves(t, depth=0):
    """Flatten a callTracer tree into (depth, type, to, gasUsed, err, revertReason)."""
    yield (depth, t.get("type"), t.get("to"), int(t.get("gasUsed", "0x0"), 16),
           t.get("error"), t.get("revertReason"))
    for c in t.get("calls", []) or []:
        yield from leaves(c, depth + 1)


def main():
    for b in PINS:
        print(f"\n########## pin {b}")
        for sel in ("provideUsdc", "provideUsdt"):
            d = data(sel, BEN, 10**6)          # 1 token in asset units
            try:
                print(sel, "1e6 ->", rpc("eth_call", [{"from": CALLER, "to": ROUTER, "data": d}, hex(b)]))
            except Exception as e:  # noqa: BLE001
                print(sel, "1e6 -> REVERT", decode_err(str(e)))
            tr = rpc("debug_traceCall", [{"from": CALLER, "to": ROUTER, "data": d}, hex(b),
                                         {"tracer": "callTracer"}])
            for row in leaves(tr):
                print("   ", row)
        for sel in ("redeemUsdc", "redeemUsdt"):
            d = data(sel, CALLER, 10**6)
            try:
                print(sel, "1e6 ->", rpc("eth_call", [{"from": CALLER, "to": ROUTER, "data": d}, hex(b)]))
            except Exception as e:  # noqa: BLE001
                print(sel, "1e6 -> REVERT", decode_err(str(e)))


if __name__ == "__main__":
    main()
