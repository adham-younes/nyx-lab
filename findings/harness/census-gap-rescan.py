#!/usr/bin/env python3
"""S83 / s56: close the enumeration gap left by the S80 census.

The S80 full-life census (findings/snapshots/pre-era-close-20261228T0540Z/) scanned
18,307,251..23,799,999 for router CloseSwap logs but 13 fifty-thousand-block chunks
returned HTTP 504 and were never fully retried, so "156 stETH closes" was a LOWER BOUND.
This harness re-scans exactly the failed ranges in 10k windows (mevblocker serves 5
windows per POST) and reports every CloseSwap log found, so the census can be labelled
exact (every window either scanned clean or reported).

Read-only: eth_getLogs only.

  NYX_LOGS=https://rpc.mevblocker.io python3 census-gap-rescan.py <ranges.txt>
"""
import json
import os
import sys
import time
import urllib.request

from Crypto.Hash import keccak

ROUTER = "0x16d104009964e694761C0bf09d7Be49B7E3C26fd"
LOGS = os.environ.get("NYX_LOGS", "https://rpc.mevblocker.io")
CLOSE_TOPIC = "0x" + keccak.new(
    digest_bits=256, data=b"CloseSwap(uint256,address,uint256,address,uint256,uint256)").hexdigest()
ASSETS = {
    "0xae7ab96520de3a18e5e111b5eaab095312d7fe84": "stETH",
    "0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48": "USDC",
    "0xdac17f958d2ee523a2206206994597c13d831ec7": "USDT",
    "0x6b175474e89094c44da98b954eedeac495271d0f": "DAI",
    "0xcd5fe23c85820f7b72d0926fc9b05b43e359b7ee": "weETH",
}
WIN = 10_000
GROUP = 5


def post(payload, tries=6):
    body = json.dumps(payload).encode()
    last = None
    for attempt in range(tries):
        req = urllib.request.Request(LOGS, body, {"content-type": "application/json",
                                                  "user-agent": "nyx-readonly/1.0"})
        try:
            with urllib.request.urlopen(req, timeout=45) as r:
                res = json.load(r)
            return res if isinstance(res, list) else [res]
        except Exception as e:
            last = e
            time.sleep(2.0 * (attempt + 1))
    raise last


def scan(windows):
    """windows: list of (lo, hi); returns {window: [logs]} and a list of failed windows."""
    got, failed = {}, []
    for i in range(0, len(windows), GROUP):
        grp = windows[i:i + GROUP]
        reqs = [{"jsonrpc": "2.0", "id": j,
                 "method": "eth_getLogs",
                 "params": [{"address": ROUTER, "topics": [CLOSE_TOPIC],
                             "fromBlock": hex(lo), "toBlock": hex(hi)}]}
                for j, (lo, hi) in enumerate(grp)]
        try:
            res = post(reqs)
        except Exception as e:
            print(f"  group {grp[0][0]}-{grp[-1][1]} FAILED: {e}", flush=True)
            failed += grp
            continue
        by_id = {}
        for item in res:
            if "result" in item:
                by_id[item["id"]] = item["result"]
            else:
                print(f"  id {item.get('id')} error {item.get('error')}", flush=True)
        for j, w in enumerate(grp):
            if j in by_id:
                got[w] = by_id[j]
            else:
                failed.append(w)
    return got, failed


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    windows = []
    for line in open(argv[1]):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        lo, hi = (int(x) for x in line.split("-"))
        for a in range(lo, hi + 1, WIN):
            windows.append((a, min(a + WIN - 1, hi)))
    print(f"# rescanning {len(windows)} windows ({windows[0][0]}..{windows[-1][1]})", flush=True)
    got, failed = scan(windows)
    n = 0
    for (lo, hi), logs in sorted(got.items()):
        for lg in logs:
            n += 1
            d = lg["data"][2:]
            asset = "0x" + d[0:64][24:]
            ts = int(d[64:128], 16)
            print(f"{int(lg['blockNumber'], 16)} {lg['transactionHash']} "
                  f"swapId={int(lg['topics'][1], 16)} asset={ASSETS.get(asset, asset)} ts={ts}")
    print(f"# windows_scanned={len(got)} failed={len(failed)} close_logs={n}")
    if failed:
        print("# FAILED WINDOWS: " + " ".join(f"{a}-{b}" for a, b in failed))
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
