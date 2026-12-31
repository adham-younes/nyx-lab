#!/usr/bin/env python3
"""Is the Lido stETH rebase cadence BLOCK-driven or TIME-driven?

S117/M-417 measured ONE interval (7,146 blocks / 86,400 s exactly) and the armed
falsifier (staleness rule) needs one thing it never measured: how wide the
"due block" window is.  If the cadence is time-driven, the due *block* is a
random variable and a flat `idle` a few hundred blocks after 26,750,233 is NOT
evidence of a fourth writer - it is block-time variance.  This harness measures
the cadence over many intervals so the verdict rule can be pre-registered.

  RPC=https://eth.drpc.org LOG_RPC=https://rpc.mevblocker.io CHUNK=9000 \
    python3 steth-rebase-cadence.py 26690000 26746957

Read-only: eth_getLogs + eth_getBlockByNumber only.  No fork, no tx, no gate.
Prints one CADENCE line plus a table; exit 0 on a verdict, 1 if the census
did not execute (rule 102: a failed census is UNMEASURED, never "no rebase").
"""
import json
import os
import statistics
import sys
import time
import urllib.error
import urllib.request

from Crypto.Hash import keccak

RPC = os.environ.get("RPC", "https://eth.drpc.org")
LOG_RPC = os.environ.get("LOG_RPC", "https://rpc.mevblocker.io")
STETH = "0xae7ab96520DE3A18E5e111B5EaAb095312D7fE84"
CHUNK = int(os.environ.get("CHUNK", "9000"))
REBASED = "TokenRebased(uint256,uint256,uint256,uint256,uint256,uint256,uint256)"
EXPECTED_S = 86400


def topic(sig):
    k = keccak.new(digest_bits=256)
    k.update(sig.encode())
    return "0x" + k.hexdigest()


def rpc(method, params, url=None, retries=6):
    body = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}
    last = None
    for i in range(retries):
        req = urllib.request.Request(
            url or RPC, json.dumps(body).encode(),
            {"content-type": "application/json", "user-agent": "curl/8.5.0"})
        try:
            with urllib.request.urlopen(req, timeout=40) as r:
                out = json.loads(r.read())
        except urllib.error.HTTPError as e:
            last = f"HTTP {e.code}"
            time.sleep(1.2 * (i + 1))
            continue
        except Exception as e:  # transport
            last = type(e).__name__
            time.sleep(0.8 * (i + 1))
            continue
        if "error" in out:
            last = json.dumps(out["error"])[:160]
            time.sleep(1.0 * (i + 1))
            continue
        return out
    return {"transport_error": last}


def census(lo, hi):
    t = topic(REBASED)
    logs, b = [], lo
    while b <= hi:
        c = min(b + CHUNK - 1, hi)
        r = rpc("eth_getLogs", [{"address": STETH, "fromBlock": hex(b),
                                 "toBlock": hex(c), "topics": [t]}], url=LOG_RPC)
        if "result" not in r:
            print(f"LOGS FAIL [{b},{c}] {str(r)[:200]}", file=sys.stderr)
            return None
        logs.extend(r["result"])
        b = c + 1
    logs.sort(key=lambda l: int(l["blockNumber"], 16))
    return logs


def block_time(bn):
    r = rpc("eth_getBlockByNumber", [hex(bn), False])
    if "result" not in r or not r["result"]:
        return None
    return int(r["result"]["timestamp"], 16)


def main():
    if len(sys.argv) < 3:
        print("usage: steth-rebase-cadence.py <lo> <hi>", file=sys.stderr)
        return 2
    lo, hi = int(sys.argv[1]), int(sys.argv[2])
    head = rpc("eth_blockNumber", [])
    print(f"# steth-rebase-cadence rpc={RPC} log_rpc={LOG_RPC} span=[{lo},{hi}] "
          f"head={int(head['result'],16) if 'result' in head else 'ERR'}")

    logs = census(lo, hi)
    if logs is None:
        print("VERDICT UNMEASURED - getLogs census did not execute (rule 102)")
        return 1
    if len(logs) < 3:
        print(f"# only {len(logs)} TokenRebased in span - widen it")
        return 1

    rows = []
    for l in logs:
        bn = int(l["blockNumber"], 16)
        ts = block_time(bn)
        # data words: timeElapsed, preShares, preEther, postShares, postEther, feesMinted
        d = l["data"][2:]
        w = [int(d[i * 64:(i + 1) * 64], 16) for i in range(6)]
        rows.append({"block": bn, "ts": ts, "report_ts": int(l["topics"][1], 16),
                     "time_elapsed": w[0], "pre_shares": w[1], "pre_ether": w[2],
                     "post_shares": w[3], "post_ether": w[4]})

    print("#  block        utc                 d_blocks  d_seconds  timeElapsed  rate_pre -> rate_post")
    prev = None
    db, ds, te = [], [], []
    for r in rows:
        d_b = "" if prev is None else str(r["block"] - prev["block"])
        d_s = "" if prev is None else str(r["ts"] - prev["ts"])
        utc = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(r["ts"])) if r["ts"] else "?"
        rate_pre = r["pre_ether"] / r["pre_shares"] if r["pre_shares"] else 0
        rate_post = r["post_ether"] / r["post_shares"] if r["post_shares"] else 0
        print(f"  {r['block']:<12} {utc:<19} {d_b:>9} {d_s:>10} {r['time_elapsed']:>12}  "
              f"{rate_pre:.18f} -> {rate_post:.18f}")
        if prev is not None:
            db.append(r["block"] - prev["block"])
            ds.append(r["ts"] - prev["ts"])
        te.append(r["time_elapsed"])
        prev = r

    # block time over the same span, independent of the events
    ts_lo, ts_hi = rows[0]["ts"], rows[-1]["ts"]
    span_blocks = rows[-1]["block"] - rows[0]["block"]
    mean_bt = (ts_hi - ts_lo) / span_blocks if span_blocks else None

    print(f"# intervals={len(db)}  d_blocks={sorted(set(db))}  "
          f"d_seconds={sorted(set(ds))}  timeElapsed_set={sorted(set(te))}")
    print(f"# mean block time over span = {mean_bt:.5f} s/block "
          f"({span_blocks} blocks / {ts_hi - ts_lo} s)")

    # The oracle declares its own accounting period in `timeElapsed`; the block
    # number it lands on is a consequence of when the report tx was mined.
    elapsed_fixed = len(set(te)) == 1 and abs(te[0] - EXPECTED_S) <= 1
    wall_fixed = len(set(ds)) == 1
    if elapsed_fixed and wall_fixed:
        verdict = "CONSTANT_BOTH"
    elif elapsed_fixed:
        verdict = "TIME_DRIVEN"
    elif wall_fixed:
        verdict = "BLOCK_DRIVEN"
    else:
        verdict = "MIXED"
    spread = max(db) - min(db)
    jitter = max(ds) - min(ds)
    print(f"CADENCE {verdict} | intervals={len(db)} timeElapsed_set={sorted(set(te))} "
          f"d_seconds_set={sorted(set(ds))} d_blocks_set={sorted(set(db))} "
          f"block_spread={spread} wall_jitter={jitter}s mean_block_time={mean_bt:.5f} "
          f"due_window_blocks={rows[-1]['block'] + min(db)}..{rows[-1]['block'] + max(db)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
