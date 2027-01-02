#!/usr/bin/env python3
"""s134: offline analysis of a saved lido-oracle-clock.py output.

The clock harness prints the table and projects the NEXT event with a block time
averaged over the whole scanned span.  That projection conflates two clocks:

  * the ORACLE frame (reportTimestamp, an indexed log topic) -- an integer cadence;
  * block production, whose rate drifts, so any BLOCK window inherits the drift.

This script reads a committed snapshot and separates them: latency quantization
(are event blocks slot-aligned to report_ts?), the per-interval block gaps, and the
next window under both the full-span and the last-interval block time.  It
reproduces from the saved file alone -- no RPC.

usage: python3 findings/harness/oracle-clock-analyze.py <oracle-clock.txt> [expect_s]
"""
import calendar
import re
import statistics
import sys
import time

ROW = re.compile(r"^\s+(\d+)\s+(\S+)\s+(\S+)\s+(-?\d+)\s+(\d+)\s+(\S+)\s*$")


def utc(ts):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ts))


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__.strip().splitlines()[-1])
    expect_s = int(sys.argv[2]) if len(sys.argv) > 2 else 86400
    rows = []
    for line in open(sys.argv[1]):
        m = ROW.match(line)
        if m:
            rows.append({"block": int(m.group(1)), "report_utc": m.group(3),
                         "latency": int(m.group(4))})
    if len(rows) < 3:
        raise SystemExit(f"ABORT: only {len(rows)} rows parsed from {sys.argv[1]}")

    lat = [r["latency"] for r in rows]
    gaps = [rows[i]["block"] - rows[i - 1]["block"] for i in range(1, len(rows))]
    span_blocks = rows[-1]["block"] - rows[0]["block"]
    span_bt = ((len(rows) - 1) * expect_s) / span_blocks
    last_bt = expect_s / gaps[-1]

    print(f"# rows={len(rows)} span_blocks={span_blocks} "
          f"span_s={(len(rows) - 1) * expect_s}")
    print(f"# latency set (sorted) = {sorted(set(lat))}")
    print(f"# latency band = [{min(lat)}, {max(lat)}] spread={max(lat) - min(lat)} s")
    print(f"# latency histogram = {sorted((v, lat.count(v)) for v in set(lat))}")
    print(f"# latency mod 12 = {sorted(set(v % 12 for v in lat))} "
          f"(0 => every event block is slot-aligned to report_ts)")
    print(f"# latency in slots = {sorted(set(v // 12 for v in lat))}")
    print(f"# block gap: min={min(gaps)} max={max(gaps)} mean={statistics.mean(gaps):.2f} "
          f"median={statistics.median(gaps)} n={len(gaps)}")
    print(f"# gap expected at span block time = {expect_s / span_bt:.2f} blocks")
    print(f"# block time span  = {span_bt:.5f} s/block ({span_blocks} blocks)")
    print(f"# block time last  = {last_bt:.5f} s/block ({gaps[-1]} blocks)")

    last = rows[-1]
    report_ts = calendar.timegm(time.strptime(last["report_utc"], "%Y-%m-%dT%H:%M:%SZ"))
    nxt_ts = report_ts + expect_s
    print(f"# last event block={last['block']} report={last['report_utc']} "
          f"latency={last['latency']} s")
    print(f"# next report_ts = {nxt_ts} ({utc(nxt_ts)}) "
          f"[exact only if the cadence is {expect_s} s]")
    for label, bt in (("span", span_bt), ("last-interval", last_bt)):
        # offset from the LAST event block: one full frame plus the latency change
        lo = last["block"] + int((expect_s + min(lat) - last["latency"]) / bt)
        hi = last["block"] + int((expect_s + max(lat) - last["latency"]) / bt) + 1
        print(f"# next block window ({label} block time {bt:.5f}) = [{lo}, {hi}] "
              f"width={hi - lo} blocks")
    print(f"# next window, time form = {utc(nxt_ts + min(lat))} .. {utc(nxt_ts + max(lat))}")

    # out-of-sample: how wide must a BLOCK window be?  Two naive estimators, both
    # fitted only on intervals strictly before the one they predict.
    print("# out-of-sample block prediction error (the frame is exact, the block is not):")
    errs_p, errs_m = [], []
    for i in range(2, len(gaps)):
        prev_only = gaps[:i]
        pred_p = round(expect_s / (expect_s / gaps[i - 1]))          # persistence
        pred_m = round(expect_s / (expect_s / statistics.mean(prev_only)))  # running mean
        errs_p.append(gaps[i] - pred_p)
        errs_m.append(gaps[i] - pred_m)
        print(f"    interval {i + 1:>2}: actual={gaps[i]:>5} persistence={pred_p:>5} "
              f"err={gaps[i] - pred_p:>+5}  running-mean={pred_m:>5} err={gaps[i] - pred_m:>+5}")
    for label, e in (("persistence", errs_p), ("running-mean", errs_m)):
        print(f"# {label:<13} |err| mean={statistics.mean(abs(x) for x in e):.2f} "
              f"max={max(abs(x) for x in e)} blocks over {len(e)} predictions")
    return 0


if __name__ == "__main__":
    sys.exit(main())
