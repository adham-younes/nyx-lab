#!/usr/bin/env python3
"""
ipToken mint/burn ledger reconciliation (READ-ONLY).

Purpose: definitive test of the ipToken mint/burn accounting class.
  Identity under test:  Sum(mint) - Sum(burn)  ==  totalSupply(head)
where a mint is a Transfer from address(0) and a burn is a Transfer to address(0).
Any non-event supply change, a non-standard totalSupply, or a mint/burn path that
does not emit Transfer(address(0)/..) would break the identity.

Also cross-checks, on a sample of windows, that the *observed* totalSupply change
between window endpoints equals the net of mint/burn events inside the window
(independent of the event accounting).

Methods used (all read-only): eth_blockNumber, eth_getCode, eth_call, eth_getLogs.
Endpoint: https://rpc.mevblocker.io (keyless archive; serves deep getLogs AND
archive eth_call / eth_getCode to >= 2,000,000 blocks).

Usage: python3 iptoken-mintburn-reconcile.py <token_addr> [label] [head_block]
"""
import json, sys, time, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor

RPC = "https://rpc.mevblocker.io"
TRANSFER = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
ZERO = "0x" + "00" * 32
RANGE = 10000
WORKERS = 6


def rpc(method, params, tries=5):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(
                RPC, data=body,
                headers={"Content-Type": "application/json",
                         "User-Agent": "Mozilla/5.0", "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=60) as f:
                return json.loads(f.read())
        except urllib.error.HTTPError as e:
            last = e
            if e.code in (429, 502, 503, 504):
                time.sleep(1.5 * (i + 1)); continue
            raise
        except Exception as e:
            last = e; time.sleep(1.0 * (i + 1))
    raise last


def call(to, data, block):
    j = rpc("eth_call", [{"to": to, "data": data}, block])
    r = j.get("result", "0x")
    return int(r, 16) if r not in ("0x", "", None) else 0


def first_block_with_code(addr, lo, hi):
    """Smallest block in (lo,hi] whose eth_getCode is non-empty. Assumes code@lo empty."""
    # invariant: code@lo empty (or unknown), code@hi present
    while lo + 1 < hi:
        mid = (lo + hi) // 2
        code = rpc("eth_getCode", [addr, hex(mid)]).get("result", "0x")
        if code and code != "0x":
            hi = mid
        else:
            lo = mid
    return hi


def get_logs_window(addr, a, b):
    """Return list of Transfer logs in [a,b]; subdivide on the >10000-result cap."""
    j = rpc("eth_getLogs", [{"address": addr, "topics": [TRANSFER],
                             "fromBlock": hex(a), "toBlock": hex(b)}])
    if "result" in j:
        return j["result"]
    err = j.get("error", {})
    msg = err.get("message", "")
    if "10000" in msg and b > a:
        mid = (a + b) // 2
        return get_logs_window(addr, a, mid) + get_logs_window(addr, mid + 1, b)
    raise RuntimeError("getLogs error [%d,%d]: %r" % (a, b, err))


def scan(addr, lo, hi):
    ranges = [(s, min(s + RANGE - 1, hi)) for s in range(lo, hi + 1, RANGE)]
    print("scan windows:", len(ranges), "range [%d,%d]" % (lo, hi), flush=True)

    def work(r):
        return get_logs_window(addr, r[0], r[1])

    logs = []
    done = 0
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=WORKERS) as ex:
        for chunk in ex.map(work, ranges):
            logs.extend(chunk)
            done += 1
            if done % 100 == 0:
                el = time.time() - t0
                print("  %d/%d windows, %d logs, %.0fs" % (done, len(ranges), len(logs), el), flush=True)
    print("scan done: %d windows, %d Transfer logs, %.1fs" % (len(ranges), len(logs), time.time() - t0), flush=True)
    return logs


def main():
    addr = sys.argv[1]
    label = sys.argv[2] if len(sys.argv) > 2 else addr
    head = int(sys.argv[3]) if len(sys.argv) > 3 else int(rpc("eth_blockNumber", [])["result"], 16)
    print("=== mint/burn reconcile: %s (%s) head=%d ===" % (label, addr, head), flush=True)

    ts_head = call(addr, "0x18160ddd", hex(head))
    name_hex = rpc("eth_call", [{"to": addr, "data": "0x06fdde03"}, "latest"]).get("result", "0x")
    decimals = call(addr, "0x313ce567", "latest")
    print("totalSupply(head) = %d" % ts_head)
    print("decimals = %d" % decimals)

    # deploy block: bracket [18_000_000 (empty), head (present)]
    lo = 18000000
    if rpc("eth_getCode", [addr, hex(lo)]).get("result", "0x") not in ("0x", ""):
        lo = 17500000
    deploy = first_block_with_code(addr, lo, head)
    ts_deploy = call(addr, "0x18160ddd", hex(deploy))
    ts_before = call(addr, "0x18160ddd", hex(deploy - 1)) if deploy > 0 else 0
    print("deploy block (first code) = %d" % deploy)
    print("totalSupply(deploy-1) = %d ; totalSupply(deploy) = %d" % (ts_before, ts_deploy))

    logs = scan(addr, deploy, head)

    mint = burn = 0
    nmint = nburn = ntransfer = 0
    mint_events = []
    burn_events = []
    for lg in logs:
        topics = lg["topics"]
        frm = topics[1] if len(topics) > 1 else None
        to = topics[2] if len(topics) > 2 else None
        val = int(lg["data"], 16) if lg["data"] not in ("0x", "") else 0
        rec = (int(lg["blockNumber"], 16), lg["transactionHash"], val)
        if frm == ZERO:
            mint += val; nmint += 1; mint_events.append(rec)
        elif to == ZERO:
            burn += val; nburn += 1; burn_events.append(rec)
        else:
            ntransfer += 1

    net = mint - burn
    print("\n--- RESULT ---")
    print("mint events: %d  sum = %d" % (nmint, mint))
    print("burn events: %d  sum = %d" % (nburn, burn))
    print("plain transfers: %d" % ntransfer)
    print("Sum(mint)-Sum(burn) = %d" % net)
    print("totalSupply(head)   = %d" % ts_head)
    print("RESIDUAL            = %d" % (net - ts_head))
    print("MATCH" if net == ts_head else "MISMATCH")

    if mint_events:
        print("first mint blk=%d tx=%s val=%d" % mint_events[0])
        print("last  mint blk=%d tx=%s val=%d" % mint_events[-1])
    if burn_events:
        print("first burn blk=%d tx=%s val=%d" % burn_events[0])
        print("last  burn blk=%d tx=%s val=%d" % burn_events[-1])

    # independent cross-check: observed totalSupply change vs window net, on sampled windows
    print("\n--- dSupply cross-check (event net vs observed TS change) ---")
    sample = []
    # sample up to 15 windows that contain a mint/burn, spread across history
    event_blocks = sorted(set([r[0] for r in mint_events] + [r[0] for r in burn_events]))
    step = max(1, len(event_blocks) // 15) if event_blocks else 1
    for blk in event_blocks[::step][:15]:
        w0 = (blk // RANGE) * RANGE
        w1 = min(w0 + RANGE - 1, head)
        sample.append((w0, w1))
    for w0, w1 in sample:
        wlogs = get_logs_window(addr, w0, w1)
        wnet = 0
        for lg in wlogs:
            t = lg["topics"]; v = int(lg["data"], 16) if lg["data"] not in ("0x", "") else 0
            if len(t) > 1 and t[1] == ZERO:
                wnet += v
            elif len(t) > 2 and t[2] == ZERO:
                wnet -= v
        ds = call(addr, "0x18160ddd", hex(w1)) - call(addr, "0x18160ddd", hex(w0 - 1))
        ok = "OK" if ds == wnet else "MISMATCH"
        print("  window [%d,%d] events_net=%d dSupply=%d %s" % (w0, w1, wnet, ds, ok))

    out = {
        "token": label, "addr": addr, "head": head, "deploy": deploy,
        "ts_head": ts_head, "ts_deploy": ts_deploy, "ts_before": ts_before,
        "nmint": nmint, "nburn": nburn, "ntransfer": ntransfer,
        "mint_sum": mint, "burn_sum": burn, "net": net, "residual": net - ts_head,
        "match": net == ts_head,
    }
    print("\nJSON", json.dumps(out))


if __name__ == "__main__":
    main()
