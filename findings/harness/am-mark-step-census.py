#!/usr/bin/env python3
"""S159 / s132: enumerate EVERY step of the out-of-scope AM mark inside a span, not just the first.

lane-step-locate.py answers "where did the first step land".  A per-block drift RATE
quoted from two pins is a secant over an unknown number of steps, so it is only a rate
if the steps are many and evenly spaced.  This harness enumerates each step block in
(lo, hi], decomposes it into share / supply / asset components, and checks the closed
identity mw == floor(shares * totalAssets / totalSupply) at every touched pin -- so a
"drift" can be labelled FEE_MINT (supply up, assets flat), ASSET_STEP (assets moved at
constant supply), BURN (supply down) or MIXED, instead of being projected.

Read-only: eth_call only, no transaction, no fork.

  RPC=https://eth.drpc.org python3 am-mark-step-census.py <lo> <hi>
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


def identity(block):
    sh, sup, ta, mw = qty("shares", block), qty("supply", block), qty("ta", block), qty("mw", block)
    model = sh * ta // sup if sup else 0
    return sh, sup, ta, mw, mw - model


def bisect(base, lo, hi):
    """First block in (lo, hi] whose mw differs from mw(lo)."""
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if qty("mw", mid) == base:
            lo = mid
        else:
            hi = mid
    return lo, hi


def classify(d_sh, d_sup, d_ta):
    if d_sup > 0 and d_ta == 0:
        return "FEE_MINT"
    if d_sup < 0 and d_ta == 0:
        return "BURN"
    if d_sup == 0 and d_ta != 0:
        return "ASSET_STEP"
    if d_sup == 0 and d_ta == 0:
        return "MARK_ONLY"
    return "MIXED"


def accrual(lo, hi):
    """Is the per-block asset step proportional to block TIME (accrual) or to BLOCKS (drip)?"""
    print(f"# am-mark-accrual-law am={AM} span=[{lo},{hi}] rpc={RPC}")
    ta, ts = {}, {}
    for b in range(lo, hi + 1):
        ta[b] = qty("ta", b)
        blk = rpc("eth_getBlockByNumber", [hex(b), False])
        ts[b] = int(blk["timestamp"], 16)
    rows = []
    for b in range(lo + 1, hi + 1):
        dt, d = ts[b] - ts[b - 1], ta[b] - ta[b - 1]
        rate_s = -d / dt if dt else 0.0
        ann = rate_s / ta[b - 1] * 31536000 * 100
        print(f"BLOCK {b} dt={dt} d_ta={d} d_per_s={rate_s:.1f} annual_pct={ann:.9f}")
        rows.append((b, dt, d, ann))
    hist = {}
    for _, dt, _, _ in rows:
        hist[dt] = hist.get(dt, 0) + 1
    anns = sorted(r[3] for r in rows)
    med = anns[len(anns) // 2]
    off = [r for r in rows if abs(r[3] - med) > med * 1e-6]
    print(f"# SUMMARY blocks={len(rows)} dt_histogram={sorted(hist.items())} "
          f"annual_min={anns[0]:.9f} annual_median={med:.9f} annual_max={anns[-1]:.9f} "
          f"spread_ppb={(anns[-1] - anns[0]) / med * 1e9:.3f} outliers_gt_1ppm={len(off)}")
    print(f"# VERDICT steps_are_asset_only={all(r[2] < 0 for r in rows)}")
    return 0


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--accrual":
        return accrual(int(sys.argv[2]), int(sys.argv[3]))
    lo, hi = int(sys.argv[1]), int(sys.argv[2])
    print(f"# am-mark-step-census am={AM} treasury={TREASURY} span=[{lo},{hi}] rpc={RPC}")
    mw_lo, mw_hi = qty("mw", lo), qty("mw", hi)
    print(f"PINS mw@{lo}={mw_lo} mw@{hi}={mw_hi} delta={mw_hi - mw_lo} span_blocks={hi - lo}")

    steps, cur, base = [], lo, mw_lo
    while base != mw_hi:
        prev, at = bisect(base, cur, hi)
        p = {k: qty(k, prev) for k in ("mw", "shares", "supply", "ta")}
        a = {k: qty(k, at) for k in ("mw", "shares", "supply", "ta")}
        d = {k: a[k] - p[k] for k in p}
        kind = classify(d["shares"], d["supply"], d["ta"])
        fee_bp = (d["supply"] / p["supply"] * 1e4) if p["supply"] else 0.0
        print(f"STEP at {at} (prev {prev}) | d_mw={d['mw']} d_shares={d['shares']} "
              f"d_supply={d['supply']} d_ta={d['ta']} | kind={kind} "
              f"supply_move_bp={fee_bp:.6f}")
        print(f"     AT {prev} shares={p['shares']} supply={p['supply']} ta={p['ta']} mw={p['mw']}")
        print(f"     AT {at} shares={a['shares']} supply={a['supply']} ta={a['ta']} mw={a['mw']}")
        steps.append((at, d, kind))
        cur, base = at, a["mw"]

    print(f"# SUMMARY steps={len(steps)} lo={lo} hi={hi} blocks={hi - lo} "
          f"sum_d_mw={sum(s[1]['mw'] for s in steps)} total_d_mw={mw_hi - mw_lo} "
          f"reconciles={sum(s[1]['mw'] for s in steps) == mw_hi - mw_lo}")
    for kind in ("FEE_MINT", "BURN", "ASSET_STEP", "MARK_ONLY", "MIXED"):
        n = sum(1 for s in steps if s[2] == kind)
        if n:
            print(f"# KIND {kind} count={n} sum_d_mw={sum(s[1]['mw'] for s in steps if s[2] == kind)}")
    for blk in sorted({lo, hi} | {s[0] for s in steps} | {s[0] - 1 for s in steps}):
        sh, sup, ta, mw, resid = identity(blk)
        print(f"IDENTITY {blk} shares={sh} supply={sup} ta={ta} mw={mw} residual={resid}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
