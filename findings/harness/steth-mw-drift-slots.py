#!/usr/bin/env python3
"""S145 / s118: decompose the stETH treasury `maxWithdraw` drift on WALL CLOCK, not on slot count.

S143/M-513 measured the AM leg's per-second accrual as dTA/dt = -191,045,270,250 wei/s, i.e.
treasury maxWithdraw at -2,989,243,297 wei/s (-35,870,919,564 wei per 12 s block).  Every
cross-tick check so far (s117) converted a BLOCK span to seconds with the assumption
`elapsed = 12 * (hi - lo)`, so a missed slot and a rate change are indistinguishable:
both make the observed delta larger than `rate * 12 * nblocks`.

This harness removes the assumption.  It reads the timestamp of EVERY block in the span
(eth_getBlockByNumber), so `elapsed` is measured, not assumed, and prints:

  * observed delta of mw between the two pins, the wall-clock elapsed, and the residual
    against `rate * elapsed`;
  * implied skipped slots = elapsed/12 - (hi - lo), with the explicit list of every
    inter-block gap > 12 s (the skipped-slot witness);
  * a second, independent leg: `shares(treasury)` and `totalSupply` of the vault at both
    pins, so a pure rate move is separated from a share move.

Read-only: eth_call / eth_getBlockByNumber only.

  RPC=https://eth.drpc.org python3 steth-mw-drift-slots.py [lo] [hi]
  RPC=... PINS=26754637,26754668,26754699 python3 steth-mw-drift-slots.py
  RPC=... AM=0x43Ee.. TREASURY=0x1370.. python3 steth-mw-drift-slots.py 26754637 26754699

Default span = the last tick's pin -> head-1.  PINS switches to a multi-pin drift
profile (per-interval delta and per-block rate), which is how a STEP is separated from
a DRIFT on a lane whose `mw` direction has changed.
"""
import json
import os
import sys
import urllib.request

RPC = os.environ.get("RPC", "https://eth.drpc.org")
AM = os.environ.get("AM", "0xb8a451107a9f87fde481d4d686247d6e43ed715e")
TREASURY = os.environ.get("TREASURY", "0x63395EDAF74a80aa1155dB7Cd9BBA976a88DeE4E")
RATE_WEI_PER_S = -2989243297  # M-513, sign corrected at s116

SEL_MW = "0xce96cb77"      # maxWithdraw(address)
SEL_BAL = "0x70a08231"     # balanceOf(address)
SEL_TS = "0x18160ddd"      # totalSupply()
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


def call(to, data, block):
    return int(rpc("eth_call", [{"to": to, "data": data}, hex(block)]), 16)


def word(addr):
    return addr.lower().replace("0x", "").rjust(64, "0")


def ts(block):
    b = rpc("eth_getBlockByNumber", [hex(block), False])
    if not b:
        raise RuntimeError(f"no block {block}")
    return int(b["timestamp"], 16)


def multi_pin(pins):
    print(f"# steth-mw-drift-slots PINS mode am={AM} treasury={TREASURY} rpc={RPC} pins={pins}")
    prev = None
    for b in pins:
        mw = call(AM, SEL_MW + word(TREASURY), b)
        sh = call(AM, SEL_BAL + word(TREASURY), b)
        sup = call(AM, SEL_TS, b)
        ta = call(AM, SEL_TA, b)
        t = ts(b)
        line = f"PIN {b} mw={mw} shares={sh} ts={t} vault_supply={sup} totalAssets={ta}"
        if prev:
            pb, pmw, pt, psup, pta = prev
            dn = b - pb
            dt = t - pt
            line += (f" | d_mw={mw - pmw} d_blocks={dn} d_ts={dt} "
                     f"per_block={(mw - pmw) / dn:.1f} per_s={(mw - pmw) / dt:.1f}"
                     f" | d_supply={sup - psup} d_totalAssets={ta - pta}")
        print(line)
        prev = (b, mw, t, sup, ta)
    return 0


def main():
    pins = os.environ.get("PINS")
    if pins:
        return multi_pin([int(p) for p in pins.split(",")])
    lo = int(sys.argv[1]) if len(sys.argv) > 1 else 26754637
    hi = int(sys.argv[2]) if len(sys.argv) > 2 else int(rpc("eth_blockNumber", []), 16) - 1
    print(f"# steth-mw-drift-slots am={AM} treasury={TREASURY} span=[{lo}, {hi}] "
          f"rpc={RPC} rate={RATE_WEI_PER_S} wei/s")

    mw_lo, mw_hi = call(AM, SEL_MW + word(TREASURY), lo), call(AM, SEL_MW + word(TREASURY), hi)
    sh_lo = call(AM, SEL_BAL + word(TREASURY), lo)
    sh_hi = call(AM, SEL_BAL + word(TREASURY), hi)
    ts_lo, ts_hi = ts(lo), ts(hi)

    stamps = {}
    for b in range(lo, hi + 1):
        stamps[b] = ts(b)
    gaps = [(b, stamps[b] - stamps[b - 1]) for b in range(lo + 1, hi + 1)
            if stamps[b] - stamps[b - 1] != 12]

    elapsed = ts_hi - ts_lo
    slots = hi - lo
    obs = mw_hi - mw_lo
    pred = RATE_WEI_PER_S * elapsed
    resid = obs - pred
    implied = elapsed / 12.0

    print(f"PIN lo={lo} mw={mw_lo} shares={sh_lo} ts={ts_lo}")
    print(f"PIN hi={hi} mw={mw_hi} shares={sh_hi} ts={ts_hi}")
    print(f"WALL elapsed={elapsed}s over {slots} slots | assumed-by-slot-count={12 * slots}s "
          f"| excess={elapsed - 12 * slots}s")
    print(f"MW   observed={obs} predicted={pred} residual={resid} "
          f"({resid / abs(pred) if pred else 0:.3e} of the span)")
    print(f"IMPLIED_SLOTS {implied:.4f} vs slot_count {slots} => skipped="
          f"{implied - slots:.4f}")
    print(f"SHARES step={sh_hi - sh_lo} ({'pure rate move' if sh_hi == sh_lo else 'SHARE MOVE'})")
    print(f"GAPS n={len(gaps)}")
    for b, d in gaps:
        print(f"   gap block={b} dt={d}s")
    verdict = "RATE_CONSTANT_WALLCLOCK_EXPLAINED" if abs(resid) < 1e6 else "RESIDUAL_LARGE"
    if sh_hi != sh_lo:
        verdict = "SHARE_MOVE"
    print(f"# VERDICT {verdict}")


if __name__ == "__main__":
    main()
