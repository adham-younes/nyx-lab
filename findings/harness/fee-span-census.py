#!/usr/bin/env python3
"""s122: fee-update census for the ONE still-unmeasured span, [deploy, 26,400,000).

The brief has carried "fee history below 26,400,000 is UNMEASURED" since s115.  This
census measures it as a COUNT over a covered denominator (rule 146: quote the count,
never "unchanged since"), and reports every chunk that did not answer as UNMEASURED
(rule 102: a failed range is never 0).

  * deploy block of the WithdrawManager is resolved by code-presence bisect, not assumed
    (rule 166 corollary: a bound you can measure, you measure);
  * eth_getLogs on the manager, topic-filtered to the two fee-update events, adaptive
    chunk (halves on range-limit / 5xx / timeout, never silently skips);
  * dedupe by (tx_hash, topic0) so overlapping chunks cannot double-count;
  * prints coverage (blocks answered / blocks requested) BEFORE the counts, then the
    count, the block/tx list and the chunk that failed.

A second, independent lens (`--mode value-bisect`) walks the SAME span with
`eth_call getWithdrawFee()` pins and RECURSIVE bisect: two blocks with different values
cannot be adjacent, so every transition inside the span is dated to one block without
`eth_getLogs` at all. Its blind spot is the one the log lens does not have -- a set and a
revert back to the same value strictly inside one pin interval leaves both endpoints
equal -- so the two lenses are reported side by side and neither claims the other's
coverage.

Read-only: eth_getLogs, eth_call, eth_getCode, eth_blockNumber only.
usage: python3 fee-span-census.py [--from N] [--to N] [--chunk N] [--state FILE]
       python3 fee-span-census.py --mode value-bisect [--from N] [--to N] [--pin N]
"""
import json
import os
import sys
import time
import urllib.request

MANAGER = "0xad88f84c152f9a65f71472235f9e8f3f63abee79"
TOPICS = {
    "0x07695b29775442d5e4836f94223aa3460d93774d5cb9e03119815f418e2a61c4": "RequestFeeUpdated",
    "0x9a1f74aeeb037eb3d45b22a56376dadd6ba6ded25ec3727e520415f6c76768a9": "WithdrawFeeUpdated",
}
LOG_RPC = os.environ.get("LOG_RPC", "https://rpc.mevblocker.io")
CODE_RPC = os.environ.get("RPC", "https://eth.drpc.org")


def rpc(url, method, params, tries=6, timeout=60):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, body, {"content-type": "application/json",
                                                    "user-agent": "curl/8.5.0"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                j = json.loads(r.read())
            if "error" in j:
                last = j["error"]
                msg = str(last.get("message", ""))
                if "exceeds limit" in msg:
                    raise RuntimeError("RANGE_LIMIT:" + msg)
                time.sleep(1.5 + 2 * i)
                continue
            return j["result"]
        except RuntimeError:
            raise
        except Exception as e:  # 5xx, timeout, decode
            last = e
            time.sleep(1.5 + 2 * i)
    raise RuntimeError("rpc_gave_up %s %s: %s" % (method, params, last))


def code_at(block):
    r = rpc(CODE_RPC, "eth_getCode", [MANAGER, hex(block)])
    return isinstance(r, str) and r not in ("0x", "0x0", "")


def deploy_block(hi):
    """last-empty / first-present boundary; hi must have code."""
    if not code_at(hi):
        raise SystemExit("MANAGER has no code at %d - wrong address" % hi)
    lo = 0
    while lo + 1 < hi:
        mid = (lo + hi) // 2
        if code_at(mid):
            hi = mid
        else:
            lo = mid
    return hi


def get_logs(f, t):
    return rpc(LOG_RPC, "eth_getLogs", [{
        "address": MANAGER,
        "fromBlock": hex(f),
        "toBlock": hex(t - 1),
        "topics": [list(TOPICS)],
    }])


def _sel(sig):
    from Crypto.Hash import keccak
    k = keccak.new(digest_bits=256)
    k.update(sig.encode())
    return "0x" + k.hexdigest()[:8]


SEL_WFEE = _sel(os.environ.get("GETTER", "getWithdrawFee()"))


def fee_at(block):
    r = rpc(CODE_RPC, "eth_call", [{"to": MANAGER, "data": SEL_WFEE}, hex(block)])
    return int(r, 16)


def value_bisect(dep, to, pin):
    pins = list(range(dep, to, pin)) + [to - 1]
    vals = {}
    cache = {}

    def f(b):
        if b not in cache:
            cache[b] = fee_at(b)
        return cache[b]

    changes = []
    for i in range(len(pins) - 1):
        a, b = pins[i], pins[i + 1]
        if f(a) == f(b):
            continue

        def rec(lo, hi):
            if hi - lo <= 1:
                changes.append((hi, f(lo), f(hi)))
                return
            mid = (lo + hi) // 2
            if f(mid) == f(lo):
                rec(mid, hi)
            elif f(mid) == f(hi):
                rec(lo, mid)
            else:
                rec(lo, mid)
                rec(mid, hi)

        rec(a, b)

    uniq = {}
    for blk, v0, v1 in changes:
        uniq.setdefault(blk, (v0, v1))
    rows = sorted(uniq.items())
    print("VALUE-BISECT manager=%s span=[%d, %d] pins=%d pin=%d calls=%d" %
          (MANAGER, dep, to - 1, len(pins), pin, len(cache)))
    print("TRANSITIONS %d" % len(rows))
    for blk, (v0, v1) in rows:
        print("  %d %d -> %d  (%.6f%% -> %.6f%%)" % (blk, v0, v1, v0 / 1e16, v1 / 1e16))
    print("ENDPOINT %d fee=%d (%.6f%%)" % (to - 1, f(to - 1), f(to - 1) / 1e16))
    print("VERDICT MEASURED | transitions=%d over %d blocks at %d-block pin resolution" %
          (len(rows), to - dep, pin))
    print("NOTE a set-and-revert inside one pin interval leaves both endpoints equal: this lens "
          "bounds NET transitions, the log lens bounds EVENTS. Neither covers the other.")


def main():
    args = sys.argv[1:]

    def arg(name, default):
        return int(args[args.index(name) + 1]) if name in args else default

    head = int(rpc(CODE_RPC, "eth_blockNumber", []), 16)
    dep = arg("--from", 0) or deploy_block(head)
    to = arg("--to", 26400000)
    if "--mode" in args and args[args.index("--mode") + 1] == "value-bisect":
        return value_bisect(dep, to, arg("--pin", 25000))
    chunk = arg("--chunk", 10000)
    state_path = args[args.index("--state") + 1] if "--state" in args else None

    base = to - dep
    covered = 0
    gaps = []
    seen = {}
    cursor = dep
    t0 = time.time()
    while cursor < to:
        hi = min(cursor + chunk, to)
        try:
            logs = get_logs(cursor, hi)
        except RuntimeError as e:
            if str(e).startswith("RANGE_LIMIT") or "exceeds limit" in str(e):
                chunk = max(1000, chunk // 2)
                print("# chunk -> %d (range limit)" % chunk, flush=True)
                continue
            if hi - cursor > 1000:
                chunk = max(1000, (hi - cursor) // 2)
                print("# chunk -> %d (gave up on %d..%d: %s)" % (chunk, cursor, hi - 1, e), flush=True)
                continue
            gaps.append((cursor, hi - 1, str(e)[:120]))
            print("# UNMEASURED [%d, %d] %s" % (cursor, hi - 1, str(e)[:120]), flush=True)
            cursor = hi
            continue
        covered += hi - cursor
        for lg in logs:
            key = (lg["transactionHash"], lg["topics"][0])
            if key in seen:
                continue
            seen[key] = lg
        if logs:
            print("# [%d, %d] events=%d" % (cursor, hi - 1, len(logs)), flush=True)
        cursor = hi
        if state_path and covered % (chunk * 20) < chunk:
            with open(state_path, "w") as fh:
                json.dump({"dep": dep, "to": to, "cursor": cursor, "events": len(seen)}, fh)

    rows = sorted(seen.values(), key=lambda l: int(l["blockNumber"], 16))
    print("CENSUS manager=%s deploy=%d span=[%d, %d] chunk=%d" % (MANAGER, dep, dep, to - 1, chunk))
    print("COVERAGE blocks_answered=%d of %d (%.4f%%) failed_chunks=%d" %
          (covered, base, 100.0 * covered / base if base else 0.0, len(gaps)))
    counts = {}
    for lg in rows:
        counts[TOPICS[lg["topics"][0]]] = counts.get(TOPICS[lg["topics"][0]], 0) + 1
    print("COUNTS total=%d %s" % (len(rows), json.dumps(counts, sort_keys=True)))
    for lg in rows:
        print("  %d %s %s" % (int(lg["blockNumber"], 16), TOPICS[lg["topics"][0]], lg["transactionHash"]))
    for g in gaps:
        print("GAP [%d, %d] %s" % g)
    print("VERDICT %s | events=%d | elapsed=%.0fs" %
          ("MEASURED" if not gaps else "PARTIAL", len(rows), time.time() - t0))


if __name__ == "__main__":
    main()
