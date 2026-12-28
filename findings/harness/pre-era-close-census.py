#!/usr/bin/env python3
"""Pre-era stETH close census + out-of-sample R-book test (S80 / tick s53).

S79 left one open item: "pre-23.88M closes remain unenumerated; if that window is ever scanned,
the same two-column table (book at b-1/b, identity band at b) is the test."

This harness scans a block range for router CloseSwap logs, classifies each by the inner
entry-point selector (batchExecutor unwrapped), and for every stETH close prints the
two-column table: book(b-1)/book(b) from the AmmStorage, and the identity band at b
(gap = GLPB - N, N = supply * lens_rate / 1e18).

Read-only: eth_getLogs / eth_getTransactionByHash / eth_call / eth_blockNumber.
No transaction, no fork, no gate op.

  NYX_RPC=https://eth.drpc.org NYX_LOGS=https://rpc.mevblocker.io \
    python3 pre-era-close-census.py [START] [END]
"""
import json
import os
import sys
import time
import urllib.request

from Crypto.Hash import keccak

RPC = os.environ.get("NYX_RPC", "https://eth.drpc.org")
LOGS = os.environ.get("NYX_LOGS", "https://rpc.mevblocker.io")
ROUTER = "0x16d104009964e694761C0bf09d7Be49B7E3C26fd"
STOR = "0x08a8Ec037DF2e54194B397cd7c761631440197c6"   # AmmStorageEthProxy (book lives here)
ST_TRE = "0x63395EDAF74a80aa1155dB7Cd9BBA976a88DeE4E"  # AmmTreasuryEthProxy
IPSTETH = "0xc40431b6C510AeB45Fbb5e21E40D49F12b0c1F0c"
STETH = "0xae7ab96520DE3A18E5e111B5EaAb095312D7fE84"

SEL_BOOK = "0x6c2c986e"     # getBalancesForOpenSwap()
SEL_SUPPLY = "0x18160ddd"   # totalSupply()


def sel(sig):
    return "0x" + keccak.new(digest_bits=256, data=sig.encode()).hexdigest()[:8]


TUPLE = ("((uint256,uint256,uint256,int256,uint256,uint256,uint256,bytes),"
         "(uint256,uint256,uint256,int256,uint256,uint256,uint256,bytes))")
NAMES = {}
for pool in ("StEth", "Usdc", "Usdt", "WeEth", "Dai"):
    NAMES[sel(f"closeSwaps{pool}(address,uint256[],uint256[],{TUPLE})")] = f"closeSwaps{pool}"
    NAMES[sel(f"emergencyCloseSwaps{pool}(address,uint256[],uint256[],{TUPLE})")] = f"emergencyCloseSwaps{pool}"
NAMES["0x8adc2cfd"] = "batchExecutor(bytes[])"
CLOSE_TOPIC = "0x" + keccak.new(digest_bits=256,
                                data=b"CloseSwap(uint256,address,uint256,address,uint256,uint256)").hexdigest()


def rpc(ep, method, params, tries=4):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    req = urllib.request.Request(ep, body, {"content-type": "application/json",
                                            "user-agent": "nyx-readonly/1.0"})
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                res = json.load(r)
            if "result" not in res:
                raise RuntimeError(res.get("error"))
            return res["result"]
        except Exception:
            if attempt == tries - 1:
                raise
            time.sleep(1.5 * (attempt + 1))


def call(to, data, blk):
    raw = rpc(RPC, "eth_call", [{"to": to, "data": data}, hex(blk)])
    return raw


def unwrap_batch(data_hex):
    body = bytes.fromhex(data_hex[10:])
    off = int.from_bytes(body[0:32], "big")
    n = int.from_bytes(body[off:off + 32], "big")
    base = off + 32
    out = []
    for i in range(n):
        eo = base + int.from_bytes(body[base + 32 * i:base + 32 * (i + 1)], "big")
        ln = int.from_bytes(body[eo:eo + 32], "big")
        out.append("0x" + body[eo + 32:eo + 32 + ln].hex())
    return out


def classify(data_hex):
    outer = data_hex[:10]
    if outer == "0x8adc2cfd":
        return [NAMES.get(c[:10], c[:10]) for c in unwrap_batch(data_hex)]
    return [NAMES.get(outer, outer)]


def book(blk):
    raw = call(STOR, SEL_BOOK, blk)
    if raw in ("0x", ""):
        return None
    return [int(raw[2 + 64 * i: 2 + 64 * (i + 1)], 16) for i in range(4)]


def fmt_book(b):
    return "None" if b is None else "(" + ",".join(f"{w/1e18:g}" for w in b) + ")"


def state(blk):
    """(supply, rate, N, GLPB, gap) at blk; None fields on revert."""
    try:
        supply = int(call(IPSTETH, SEL_SUPPLY, blk), 16)
    except Exception:
        supply = None
    try:
        rate = int(call(ROUTER, sel("getIpTokenExchangeRate(address)") + STETH[2:].lower().rjust(64, "0"), blk), 16)
    except Exception:
        rate = None
    try:
        glpb = int(call(ST_TRE, sel("getLiquidityPoolBalance()"), blk), 16)
    except Exception:
        glpb = None
    if None in (supply, rate, glpb):
        return supply, rate, None, glpb, None
    n = supply * rate // 10**18
    return supply, rate, n, glpb, glpb - n


def get_logs(start, end):
    out, fails, win = [], 0, 10000
    b = start
    while b <= end:
        hi = min(b + win - 1, end)
        try:
            got = rpc(LOGS, "eth_getLogs", [{"address": ROUTER, "fromBlock": hex(b),
                                             "toBlock": hex(hi), "topics": [CLOSE_TOPIC]}])
        except Exception as e:
            fails += 1
            print(f"  window {b}-{hi} FAILED: {e}", flush=True)
            b = hi + 1
            continue
        for lg in got:
            out.append((int(lg["blockNumber"], 16), lg["transactionHash"]))
        b = hi + 1
    return out, fails


def state_pins(start, end, step):
    """M-276 state rule out of sample: empty book => |gap| <= supply/2e18+1; live book => stale."""
    print("pin        | book                       | N                 | GLPB              | gap              | band", flush=True)
    rows = []
    b = start
    while b <= end:
        bk = book(b)
        sp, rt, n, gp, gap = state(b)
        band = "N/A"
        if gap is not None and sp:
            band = "TIGHT" if abs(gap) <= sp // (2 * 10**18) + 1 else "STALE"
        rows.append((b, bk, gap, band))
        print(f"{b} | {fmt_book(bk):26s} | {str(n):17s} | {str(gp):17s} | {str(gap):16s} | {band}", flush=True)
        b += step
    empty = [r for r in rows if r[1] is not None and all(w == 0 for w in r[1])]
    live = [r for r in rows if r[1] is not None and not all(w == 0 for w in r[1])]
    print(f"\nempty-book pins: {len(empty)}  max|gap|={max((abs(r[2]) for r in empty), default=None)}")
    print(f"live-book pins:  {len(live)}  |gap| range={[min((abs(r[2]) for r in live), default=None), max((abs(r[2]) for r in live), default=None)]}")
    print("violations (empty book with |gap| > supply/2e18+1):",
          [r[0] for r in empty if r[3] == "STALE"] or "none")


def lane_boundary():
    """Independent re-check of S74/M-248's first readable stETH-lane block."""
    data = sel("getIpTokenExchangeRate(address)") + STETH[2:].lower().rjust(64, "0")
    for b in (23876360, 23876361):
        try:
            print(f"lane {b}: rate={int(call(ROUTER, data, b), 16)}", flush=True)
        except Exception as e:
            print(f"lane {b}: revert ({e})", flush=True)
    code = rpc(RPC, "eth_getCode", [ROUTER, hex(23800000)])
    print(f"router code @23,800,000: {len(code)} hex chars", flush=True)


def get_logs_batched(start, end, per=5):
    """Batch `per` eth_getLogs windows into one POST (mevblocker serves 5 per POST, S78/M-272.2)."""
    out, fails, win = [], 0, 10000
    windows = []
    b = start
    while b <= end:
        hi = min(b + win - 1, end)
        windows.append((b, hi))
        b = hi + 1
    for i in range(0, len(windows), per):
        chunk = windows[i:i + per]
        body = [{"jsonrpc": "2.0", "id": j, "method": "eth_getLogs",
                 "params": [{"address": ROUTER, "fromBlock": hex(lo), "toBlock": hex(hi),
                             "topics": [CLOSE_TOPIC]}]} for j, (lo, hi) in enumerate(chunk)]
        req = urllib.request.Request(LOGS, json.dumps(body).encode(),
                                     {"content-type": "application/json",
                                      "user-agent": "nyx-readonly/1.0"})
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                res = json.load(r)
            if isinstance(res, dict):
                res = [res]
            for item in res:
                if "result" not in item:
                    raise RuntimeError(item.get("error"))
                for lg in item["result"]:
                    out.append((int(lg["blockNumber"], 16), lg["transactionHash"]))
        except Exception as e:
            fails += len(chunk)
            print(f"  chunk {chunk[0][0]}-{chunk[-1][1]} FAILED: {e}; retrying per-window", flush=True)
            for lo, hi in chunk:
                try:
                    body1 = {"jsonrpc": "2.0", "id": 1, "method": "eth_getLogs",
                             "params": [{"address": ROUTER, "fromBlock": hex(lo), "toBlock": hex(hi),
                                         "topics": [CLOSE_TOPIC]}]}
                    req1 = urllib.request.Request(LOGS, json.dumps(body1).encode(),
                                                  {"content-type": "application/json",
                                                   "user-agent": "nyx-readonly/1.0"})
                    with urllib.request.urlopen(req1, timeout=90) as r1:
                        res1 = json.load(r1)
                    if "result" not in res1:
                        raise RuntimeError(res1.get("error"))
                    fails -= 1
                    for lg in res1["result"]:
                        out.append((int(lg["blockNumber"], 16), lg["transactionHash"]))
                except Exception as e2:
                    print(f"    window {lo}-{hi} FAILED again: {e2}", flush=True)
    return out, fails


def census_batched(start, end):
    head = int(rpc(RPC, "eth_blockNumber", []), 16)
    print(f"head={head} ({hex(head)})  batched census {start}..{end}  router={ROUTER}", flush=True)
    logs, fails = get_logs_batched(start, end)
    logs = sorted(set(logs))
    print(f"logs={len(logs)} failed_windows={fails}", flush=True)
    by_pool = {}
    for b, t in logs:
        tx = rpc(RPC, "eth_getTransactionByHash", [t])
        names = classify(tx.get("input", "0x"))
        for n in names:
            by_pool.setdefault(n, []).append(b)
        print(f"  {b} {t} -> {names}", flush=True)
    print("\nby pool:", json.dumps({k: v for k, v in sorted(by_pool.items())}, indent=1), flush=True)


def main():
    if sys.argv[1:2] == ["--census-batched"]:
        census_batched(int(sys.argv[2]), int(sys.argv[3]))
        return
    if sys.argv[1:2] == ["--state-pins"]:
        state_pins(int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]))
        return
    if sys.argv[1:2] == ["--lane"]:
        lane_boundary()
        return
    start = int(sys.argv[1]) if len(sys.argv) > 1 else 23800000
    end = int(sys.argv[2]) if len(sys.argv) > 2 else 23966778

    head = int(rpc(RPC, "eth_blockNumber", []), 16)
    print(f"head={head} ({hex(head)})  scan {start}..{end}  router={ROUTER}", flush=True)

    # negative/positive control: a window known to contain swap 169 (S77 reproduced)
    ctl, _ = get_logs(24590000, 24599999)
    print(f"control 24,590,000-24,599,999 -> {len(ctl)} log(s) "
          f"{[ (b, t) for b, t in ctl ]}", flush=True)

    logs, fails = get_logs(start, end)
    print(f"\nscan result: {len(logs)} CloseSwap log(s), {fails} failed window(s)", flush=True)
    for b, t in logs:
        print(f"  {b} {t}", flush=True)

    steth_closes = []
    print("\n--- classification ---", flush=True)
    for b, t in logs:
        tx = rpc(RPC, "eth_getTransactionByHash", [t])
        names = classify(tx.get("input", "0x"))
        print(f"  {b} {t} -> {names}", flush=True)
        if any(n.startswith(("closeSwapsStEth", "emergencyCloseSwapsStEth")) for n in names):
            steth_closes.append((b, t))

    print("\n--- two-column table (stETH closes only) ---", flush=True)
    print("block      | book(b-1)                  | book(b)                    | gap(b-1)        | gap(b)          | band(b)", flush=True)
    rows = []
    for b, t in steth_closes:
        bp, ba = book(b - 1), book(b)
        sp, rp, np_, gp, gap_p = state(b - 1)
        sa, ra, na, ga, gap_a = state(b)
        band = "N/A"
        if gap_a is not None and sa:
            if abs(gap_a) <= sa // (2 * 10**18) + 1:
                band = "TIGHT"
            else:
                band = "STALE"
        rows.append((b, bp, ba, gap_p, gap_a, band))
        print(f"{b} | {fmt_book(bp):26s} | {fmt_book(ba):26s} | {str(gap_p):15s} | {str(gap_a):15s} | {band}", flush=True)

    if rows:
        tp = sum(1 for r in rows if r[5] == "TIGHT" and r[2] is not None and all(w == 0 for w in r[2]))
        fp = sum(1 for r in rows if r[5] == "STALE" and r[2] is not None and all(w == 0 for w in r[2]))
        fn = sum(1 for r in rows if r[5] == "TIGHT" and not (r[2] is not None and all(w == 0 for w in r[2])))
        tn = sum(1 for r in rows if r[5] == "STALE" and not (r[2] is not None and all(w == 0 for w in r[2])))
        print(f"\nR-book-after out of sample: tp={tp} fp={fp} fn={fn} tn={tn} "
              f"-> {'HOLDS' if fp == 0 and fn == 0 else 'REFUTED'} ({tp+tn}/{len(rows)})", flush=True)
    else:
        print("\nno stETH close in range -> rule not testable here (censored window)", flush=True)


if __name__ == "__main__":
    main()
