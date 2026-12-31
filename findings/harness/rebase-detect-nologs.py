#!/usr/bin/env python3
"""s107: a rebase detector that needs no `eth_getLogs`, so the due-tick verdict survives a LOG_RPC outage.

Both armed falsifiers date the Lido rebase from `TokenRebased` logs, and `eth_getLogs` is the one
call in the chain that drpc refuses (rule 82) and that mevblocker has timed out on (s107 multi-rpc
pin: `rpc.mevblocker.io` FAIL "The read operation timed out"). If the log provider is down at
26,750,2xx the verdict would be UNMEASURED at the single most important read of the engagement.

`Lido.getBeaconStat()` -> (depositedValidators, beaconValidators, beaconBalance) is written only by
the oracle report, so `beaconBalance` changes if and only if a report landed between two pins.
Measured here on real data:
  positive  [26,743,000, 26,743,200]  contains the independently dated event 26,743,087
  negative  [26,744,000, 26,745,000]  contains the 26,744,308 inflow / 26,744,468 outflow (S118/M-422)
  confound  a deposit moves the validator counters and leaves `beaconBalance` bit-identical (26,743,089)
`LegacyOracle.getLastCompletedReportDelta()` is also probed because it looks like the natural
detector and is NOT one: it is frozen across 26,600,000..head (5 pins, 148k blocks), i.e. a stale
field that would silently return NO_REBASE on a real event.

Read-only: eth_call only. No log call, no tx, no fork, no gate.

usage:
  RPC=https://eth.drpc.org python3 rebase-detect-nologs.py pin  <block>
  RPC=https://eth.drpc.org python3 rebase-detect-nologs.py span <lo> <hi>
  RPC=https://eth.drpc.org python3 rebase-detect-nologs.py selftest
"""
import json
import os
import sys
import urllib.request

RPC = os.environ.get("RPC", "https://eth.drpc.org")
STETH = "0xae7ab96520de3a18e5e111b5eaab095312d7fe84"
LEGACY_ORACLE = "0x442af784a788a5bd6f42a01ebe9f287a871243fb"
SEL_BEACON_STAT = "0xae2e3538"
SEL_LAST_DELTA = "0x534649c4"


def call(to, data, block):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "eth_call",
                       "params": [{"to": to, "data": data}, hex(block)]}).encode()
    req = urllib.request.Request(RPC, body, {"content-type": "application/json",
                                             "user-agent": "curl/8.5.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        out = json.loads(r.read())
    if "error" in out:
        raise RuntimeError(out["error"])
    return out["result"]


def words(hexdata):
    raw = hexdata[2:] if hexdata.startswith("0x") else hexdata
    return [int(raw[i:i + 64], 16) for i in range(0, len(raw), 64)]


def beacon_stat(block):
    w = words(call(STETH, SEL_BEACON_STAT, block))
    return w[0], w[1], w[2]


def legacy_delta(block):
    return tuple(words(call(LEGACY_ORACLE, SEL_LAST_DELTA, block)))


def span(lo, hi):
    """Return the first block in (lo, hi] whose beaconBalance differs from block lo, or None."""
    base = beacon_stat(lo)[2]
    if beacon_stat(hi)[2] == base:
        return None
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if beacon_stat(mid)[2] != base:
            hi = mid
        else:
            lo = mid
    return hi


def report(lo, hi):
    dep_lo, bev_lo, bal_lo = beacon_stat(lo)
    dep_hi, bev_hi, bal_hi = beacon_stat(hi)
    hit = span(lo, hi)
    print(f"# rebase-detect-nologs rpc={RPC} span=[{lo}, {hi}]")
    print(f"  {lo}: deposited={dep_lo} beaconValidators={bev_lo} beaconBalance={bal_lo}")
    print(f"  {hi}: deposited={dep_hi} beaconValidators={bev_hi} beaconBalance={bal_hi}")
    print(f"  d_beaconBalance = {bal_hi - bal_lo:+d}   d_validators = {bev_hi - bev_lo:+d}")
    print(f"  legacy_oracle getLastCompletedReportDelta {lo} = {legacy_delta(lo)}")
    print(f"  legacy_oracle getLastCompletedReportDelta {hi} = {legacy_delta(hi)}")
    if hit is None:
        print("VERDICT NO_REBASE - beaconBalance bit-identical across the span")
        return None
    dep_h, bev_h, bal_h = beacon_stat(hit)
    print(f"  first changed block = {hit}  (beaconBalance {bal_lo} -> {bal_h}, {bal_h - bal_lo:+d})")
    print(f"VERDICT REBASE_DETECTED at {hit} - beaconBalance stepped; no eth_getLogs used")
    return hit


def selftest():
    ok = True
    print("== control 1: positive span, must find the independently dated event 26,743,087")
    hit = report(26743000, 26743200)
    ok &= (hit == 26743087)
    print(f"  expected 26743087, got {hit} -> {'PASS' if hit == 26743087 else 'FAIL'}")
    print("\n== control 2: negative span (flow only), must stay silent")
    hit = report(26744000, 26745000)
    ok &= (hit is None)
    print(f"  expected NO_REBASE, got {hit} -> {'PASS' if hit is None else 'FAIL'}")
    print("\n== control 3: block-exactness around the event")
    for b in (26743086, 26743087, 26743088, 26743089):
        dep, bev, bal = beacon_stat(b)
        print(f"  {b}: deposited={dep} beaconValidators={bev} beaconBalance={bal}")
    print("\nSELFTEST " + ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    mode = sys.argv[1]
    if mode == "pin":
        dep, bev, bal = beacon_stat(int(sys.argv[2]))
        print(f"block {sys.argv[2]}: deposited={dep} beaconValidators={bev} beaconBalance={bal}")
        print(f"legacy_oracle delta = {legacy_delta(int(sys.argv[2]))}")
        return 0
    if mode == "span":
        return 0 if report(int(sys.argv[2]), int(sys.argv[3])) is None else 0
    if mode == "selftest":
        return selftest()
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
