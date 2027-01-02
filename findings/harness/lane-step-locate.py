#!/usr/bin/env python3
"""S154 / s127: locate a step in a lane quantity to its exact block, then attribute it.

A PINS profile shows an interval where `d_q` leaves its drift band but says nothing
about WHICH block inside the interval moved, nor which quantity moved first.  This
harness bisects one quantity to the first differing block and then prints every
watched quantity at [b-1, b] so a FLOW (a mint/burn of shares) is separated from a
REBASE (a step in assets at constant shares) and from a LIQUIDITY move (a step in
maxWithdraw at constant share value).

Read-only: eth_call only, no transaction.

  RPC=https://eth.drpc.org python3 lane-step-locate.py <lo> <hi> [QTY]
    QTY = mw | supply | ta | shares   (default mw)
"""
import json
import os
import sys
import urllib.request

RPC = os.environ.get("RPC", "https://eth.drpc.org")
AM = os.environ.get("AM", "0xb8a451107a9f87fde481d4d686247d6e43ed715e")
TREASURY = os.environ.get("TREASURY", "0x63395EDAF74a80aa1155dB7Cd9BBA976a88DeE4E")

SEL_MW = "0xce96cb77"      # maxWithdraw(address)
SEL_BAL = "0x70a08231"     # balanceOf(address)
SEL_SUPPLY = "0x18160ddd"  # totalSupply()
SEL_TA = "0x01e1d114"      # totalAssets()


def rpc(method, params, tries=4):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    last = None
    for _ in range(tries):
        try:
            req = urllib.request.Request(RPC, body, {"content-type": "application/json",
                                                    "user-agent": "curl/8.5.0"})
            with urllib.request.urlopen(req, timeout=60) as r:
                j = json.loads(r.read())
            if "error" in j:
                raise RuntimeError(j["error"])
            return j["result"]
        except Exception as e:  # noqa: BLE001
            last = e
    raise RuntimeError(f"{method} failed: {last}")


def word(addr):
    return addr.lower().replace("0x", "").rjust(64, "0")


def call(to, data, block):
    return int(rpc("eth_call", [{"to": to, "data": data}, hex(block)]), 16)


def qty(name, block):
    if name == "mw":
        return call(AM, SEL_MW + word(TREASURY), block)
    if name == "supply":
        return call(AM, SEL_SUPPLY, block)
    if name == "ta":
        return call(AM, SEL_TA, block)
    if name == "shares":
        return call(AM, SEL_BAL + word(TREASURY), block)
    raise SystemExit(f"unknown QTY {name}")


def bisect(name, lo, hi):
    """First block in (lo, hi] where `name` differs from its value at lo."""
    base = qty(name, lo)
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if qty(name, mid) == base:
            lo = mid
        else:
            hi = mid
    return lo, hi, base, qty(name, hi)


def main():
    lo = int(sys.argv[1])
    hi = int(sys.argv[2])
    name = sys.argv[3] if len(sys.argv) > 3 else "mw"
    print(f"# lane-step-locate am={AM} treasury={TREASURY} span=[{lo},{hi}] qty={name} rpc={RPC}")
    print(f"QTY_LO {name}@{lo} = {qty(name, lo)}")
    print(f"QTY_HI {name}@{hi} = {qty(name, hi)}")
    if qty(name, lo) == qty(name, hi):
        print(f"# VERDICT NO_STEP_IN_SPAN ({name} identical at both ends)")
        return 0
    prev, at, before, after = bisect(name, lo, hi)
    print(f"STEP {name} first differs at block {at} (previous block {prev}) "
          f"{before} -> {after} delta={after - before}")
    print(f"AT   {prev} | " + " ".join(f"{k}={qty(k, prev)}" for k in ("mw", "shares", "supply", "ta")))
    print(f"AT   {at} | " + " ".join(f"{k}={qty(k, at)}" for k in ("mw", "shares", "supply", "ta")))
    d_mw = qty("mw", at) - qty("mw", prev)
    d_sh = qty("shares", at) - qty("shares", prev)
    d_sup = qty("supply", at) - qty("supply", prev)
    d_ta = qty("ta", at) - qty("ta", prev)
    print(f"DELTA block {at} | d_mw={d_mw} d_shares={d_sh} d_supply={d_sup} d_ta={d_ta}")
    kind = "FLOW" if d_sup or d_sh else ("REBASE" if d_ta else "LIQUIDITY_ONLY")
    print(f"# VERDICT STEP_AT {at} kind={kind}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
