#!/usr/bin/env python3
"""S122 / s95: an INDEPENDENT, oracle-timestamp clock for the daily stETH rebase.

The armed falsifier (`steth-rebase-prereg.py check`) fires inside a BLOCK window
that S121/M-430 widened to [26,750,228, 26,750,277] by fitting 29 *block interval*
intervals.  Rule 105 says a window fitted on the sample that motivated it is only a
lower bound, so the window needs a second source that was never fitted from block
deltas.

TokenRebased carries, as its INDEXED first argument, Lido's own `reportTimestamp`
(the oracle reference-slot time) — a chain value decoded from the log topic, not
derived from any block timestamp.  If the cadence is genuinely time-driven then:

  * consecutive reportTimestamps differ by EXACTLY 86,400 s (integer test, no fit);
  * the next reportTimestamp is therefore known to the second in advance;
  * the block latency (block_ts - report_ts) is the only free quantity, and its
    spread sets the width of the due BLOCK window — measured here over all events,
    i.e. out of sample with respect to the interval fit in M-430.

Read-only: eth_getLogs / eth_getBlockByNumber only (no transaction, no fork).

usage: RPC=https://eth.drpc.org LOG_RPC=https://rpc.mevblocker.io \
         python3 findings/harness/lido-oracle-clock.py [lo hi]
"""
import importlib.util
import json
import os
import sys
import time

_here = os.path.dirname(os.path.abspath(__file__))


def _load(name):
    spec = importlib.util.spec_from_file_location(name.replace("-", "_").replace(".py", ""),
                                                  os.path.join(_here, name))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


cad = _load("steth-rebase-cadence.py")
RPC = os.environ.get("RPC", "https://eth.drpc.org")
LOG_RPC = os.environ.get("LOG_RPC", "https://rpc.mevblocker.io")
cad.RPC, cad.LOG_RPC = RPC, LOG_RPC

EXPECTED_S = 86400
DUE_WINDOW = (26750228, 26750277)   # S121/M-430, fitted on 29 block intervals
# s134: the comparison is only meaningful while the frozen window is still ahead of
# head.  Passing it as argv[3] argv[4] makes that explicit; the constant above is
# history and is NOT compared against by default (a past window halved the verdict).


def utc(ts):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ts))


def main():
    head = cad.rpc("eth_blockNumber", [])
    if "result" not in head:
        raise SystemExit(f"ABORT: head read failed: {str(head)[:120]} (rule 106)")
    head = int(head["result"], 16)
    lo = int(sys.argv[1]) if len(sys.argv) > 1 else head - 215_000
    hi = int(sys.argv[2]) if len(sys.argv) > 2 else head
    due = (int(sys.argv[3]), int(sys.argv[4])) if len(sys.argv) > 4 else None
    print(f"# lido-oracle-clock rpc={RPC} log_rpc={LOG_RPC} span=[{lo},{hi}] head={head}")

    logs = cad.census(lo, hi)
    if logs is None:
        print("VERDICT UNMEASURED - getLogs census did not execute (rule 102)")
        return 1
    if len(logs) < 3:
        print(f"# only {len(logs)} TokenRebased in span - widen it")
        return 1

    rows = []
    for l in logs:
        bn = int(l["blockNumber"], 16)
        rows.append({"block": bn, "block_ts": cad.block_time(bn),
                     "report_ts": int(l["topics"][1], 16),
                     "time_elapsed": int(l["data"][2:66], 16)})
    if any(r["block_ts"] is None for r in rows):
        print("VERDICT UNMEASURED - a block timestamp read failed (rule 102)")
        return 1

    print("#  block        block_utc            report_utc           latency_s  timeElapsed  d_report")
    d_rep, lat = [], []
    prev = None
    for r in rows:
        d = "-" if prev is None else str(r["report_ts"] - prev["report_ts"])
        print(f"  {r['block']:<12} {utc(r['block_ts'])}  {utc(r['report_ts'])}  "
              f"{r['block_ts'] - r['report_ts']:>9}  {r['time_elapsed']:>11}  {d:>9}")
        if prev is not None:
            d_rep.append(r["report_ts"] - prev["report_ts"])
        lat.append(r["block_ts"] - r["report_ts"])
        prev = r

    uniq_d = sorted(set(d_rep))
    uniq_te = sorted({r["time_elapsed"] for r in rows})
    print(f"# events={len(rows)} intervals={len(d_rep)}")
    print(f"# d_report_ts set      = {uniq_d}  -> "
          f"{'EXACT 86400' if uniq_d == [EXPECTED_S] else 'NOT EXACT (not a pure frame cadence)'}")
    print(f"# timeElapsed set      = {uniq_te}")
    print(f"# report time-of-day   = {sorted({utc(r['report_ts'])[11:] for r in rows})}")
    print(f"# block latency band   = [{min(lat)}, {max(lat)}] s (spread {max(lat) - min(lat)})")

    last = rows[-1]
    next_report_ts = last["report_ts"] + EXPECTED_S
    next_block_lo = next_report_ts + min(lat)
    next_block_hi = next_report_ts + max(lat)
    print(f"# last event           = block {last['block']} report {utc(last['report_ts'])} "
          f"latency {last['block_ts'] - last['report_ts']} s")
    print(f"# NEXT report_ts       = {next_report_ts} ({utc(next_report_ts)}) "
          f"[exact only if d_report_ts == 86400]")
    print(f"# NEXT block window    = {utc(next_block_lo)} .. {utc(next_block_hi)} "
          f"(latency band - never fitted from block intervals)")

    bt = (last["block_ts"] - rows[0]["block_ts"]) / (last["block"] - rows[0]["block"])
    k_lo = last["block"] + int((next_block_lo - last["block_ts"]) / bt)
    k_hi = last["block"] + int((next_block_hi - last["block_ts"]) / bt) + 1
    print(f"# block time over span = {bt:.5f} s/block")
    if due is None:
        print("# NEXT block (oracle)  = [%d, %d]  (no frozen window passed - NOT COMPARED)"
              % (k_lo, k_hi))
        overlaps = None
    elif due[1] < head:
        print("# NEXT block (oracle)  = [%d, %d]  vs frozen window %s: STALE (window ended "
              "%d blocks before head) - NOT COMPARED" % (k_lo, k_hi, list(due), head - due[1]))
        overlaps = None
    else:
        print(f"# NEXT block (oracle)  = [{k_lo}, {k_hi}]  vs frozen DUE_WINDOW {list(due)}")
        overlaps = not (k_hi < due[0] or k_lo > due[1])
        print(f"# OVERLAP with frozen window: {'YES' if overlaps else 'NO - independent signal disagrees'}")
        print(f"# blocks to window     = {due[0] - head} .. {due[1] - head} from head {head}")

    out = {"head": head, "events": len(rows), "d_report_ts": uniq_d,
           "time_elapsed_set": uniq_te, "latency_band": [min(lat), max(lat)],
           "last": last, "next_report_ts": next_report_ts,
           "next_block_window_oracle": [k_lo, k_hi], "frozen_due_window": list(due) if due else None,
           "overlap": overlaps, "block_time": bt}
    print("#JSON " + json.dumps(out, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
