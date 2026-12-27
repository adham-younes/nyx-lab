#!/usr/bin/env python3
"""ipToken mint/burn ledger reconciliation over a token's full life (read-only).

Test: sum(mint value) - sum(burn value) == totalSupply(), where mints/burns are
ERC-20 Transfer logs with topic1/topic2 == 0x0. Archive eth_getLogs is served
keyless by rpc.mevblocker.io (10,000-block range), see M-179.

Usage:
  python3 iptoken-mintburn-ledger.py deploy <token> <lo> <hi>     # first block with code
  python3 iptoken-mintburn-ledger.py ledger <token> <start> <end> <out.jsonl> [workers]
"""
import json, sys, time, urllib.request, urllib.error

RPC = "https://rpc.mevblocker.io"
TRANSFER = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
ZERO = "0x" + "00" * 32
STEP = 10000


def rpc(method, params, tries=6, timeout=60):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(
                RPC, data=body,
                headers={"content-type": "application/json", "User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=timeout) as f:
                return json.load(f)
        except urllib.error.HTTPError as e:
            last = f"HTTP {e.code}"
        except Exception as e:  # timeouts, resets
            last = f"{type(e).__name__}: {e}"
        time.sleep(1.5 * (i + 1))
    raise RuntimeError(f"{method} {params[:1]} failed after {tries}: {last}")


def code_size(addr, blk):
    r = rpc("eth_getCode", [addr, hex(blk)])
    if "result" not in r:
        raise RuntimeError(r)
    return len(r["result"]) // 2 - 1


def cmd_deploy(addr, lo, hi):
    a, b = code_size(addr, lo), code_size(addr, hi)
    print(f"code_size@{lo}={a} code_size@{hi}={b}", flush=True)
    if a != 0 or b == 0:
        raise SystemExit("bounds wrong: need code_size(lo)==0 and code_size(hi)>0")
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if code_size(addr, mid) > 0:
            hi = mid
        else:
            lo = mid
        print(f"  bisect lo={lo} hi={hi}", flush=True)
    blk = rpc("eth_getBlockByNumber", [hex(hi), False])["result"]
    print(json.dumps({"first_block": hi, "code_size": code_size(addr, hi),
                      "timestamp": int(blk["timestamp"], 16), "block_hash": blk["hash"],
                      "prev_block_code": code_size(addr, hi - 1)}))


def window(addr, frm, to):
    r = rpc("eth_getLogs", [{"fromBlock": hex(frm), "toBlock": hex(to),
                             "address": addr, "topics": [TRANSFER]}])
    if "error" in r:
        raise RuntimeError(str(r["error"])[:200])
    mints = burns = 0
    out = []
    for lg in r["result"]:
        frm_t = lg["topics"][1] if len(lg["topics"]) > 1 else None
        to_t = lg["topics"][2] if len(lg["topics"]) > 2 else None
        val = int(lg["data"], 16) if lg["data"] not in ("0x", "") else 0
        kind = "mint" if frm_t == ZERO else "burn" if to_t == ZERO else "move"
        if kind == "mint":
            mints += val
        elif kind == "burn":
            burns += val
        out.append({"blk": int(lg["blockNumber"], 16), "tx": lg["transactionHash"],
                    "kind": kind, "value": str(val)})
    return {"from": frm, "to": to, "n": len(out), "mints": str(mints), "burns": str(burns),
            "events": out}


def rpc_batch(items, tries=6, timeout=120):
    """items: list of (from, to). One JSON-RPC batch => one HTTP round trip."""
    batch = [{"jsonrpc": "2.0", "id": i, "method": "eth_getLogs",
              "params": [{"fromBlock": hex(a), "toBlock": hex(b),
                          "address": ADDR, "topics": [TRANSFER]}]}
             for i, (a, b) in enumerate(items)]
    body = json.dumps(batch).encode()
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(
                RPC, data=body,
                headers={"content-type": "application/json", "User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=timeout) as f:
                res = json.load(f)
            if isinstance(res, list):
                return {x["id"]: x for x in res}
            last = str(res)[:160]
        except Exception as e:
            last = f"{type(e).__name__}: {e}"
        time.sleep(2 * (i + 1))
    raise RuntimeError(f"batch({len(items)}) failed: {last}")


ADDR = None


def decode_logs(addr, frm, to, result):
    mints = burns = 0
    out = []
    for lg in result:
        frm_t = lg["topics"][1] if len(lg["topics"]) > 1 else None
        to_t = lg["topics"][2] if len(lg["topics"]) > 2 else None
        val = int(lg["data"], 16) if lg["data"] not in ("0x", "") else 0
        kind = "mint" if frm_t == ZERO else "burn" if to_t == ZERO else "move"
        if kind == "mint":
            mints += val
        elif kind == "burn":
            burns += val
        out.append({"blk": int(lg["blockNumber"], 16), "tx": lg["transactionHash"],
                    "kind": kind, "value": str(val)})
    return {"from": frm, "to": to, "n": len(out), "mints": str(mints),
            "burns": str(burns), "events": out}


def load_done(out_path):
    """Resume support: window start -> record (error windows are retried)."""
    done = {}
    try:
        with open(out_path) as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    rec = json.loads(line)
                except json.JSONDecodeError:
                    continue  # torn last line
                if "error" not in rec:
                    done[rec["from"]] = rec
    except FileNotFoundError:
        pass
    return done


def cmd_ledger(addr, start, end, out_path, batch_size=20):
    global ADDR
    ADDR = addr
    ranges = []
    f = start
    while f <= end:
        t = min(f + STEP - 1, end)
        ranges.append((f, t))
        f = t + 1
    done = load_done(out_path)
    todo = [(a, b) for a, b in ranges if a not in done]
    print(f"token={addr} start={start} end={end} windows={len(ranges)} "
          f"resumed={len(done)} todo={len(todo)} batch={batch_size}", flush=True)
    errs = 0
    tm = sum(int(r["mints"]) for r in done.values())
    tb = sum(int(r["burns"]) for r in done.values())
    with open(out_path, "a") as fh:
        for i in range(0, len(todo), batch_size):
            chunk = todo[i:i + batch_size]
            res = rpc_batch(chunk)
            for j, (a, b) in enumerate(chunk):
                item = res.get(j)
                if item is None or "error" in item:
                    errs += 1
                    msg = "missing" if item is None else str(item["error"])[:160]
                    print(f"WIN {a}..{b} ERR {msg}", flush=True)
                    fh.write(json.dumps({"from": a, "to": b, "error": msg}) + "\n")
                    continue
                rec = decode_logs(addr, a, b, item["result"])
                tm += int(rec["mints"]); tb += int(rec["burns"])
                fh.write(json.dumps(rec) + "\n")
                if rec["n"]:
                    print(f"WIN {a}..{b} n={rec['n']} mints={rec['mints']} burns={rec['burns']}", flush=True)
            fh.flush()
            if (i // batch_size) % 5 == 0:
                print(f"progress {i + len(chunk)}/{len(todo)} new windows, errs={errs}, "
                      f"mints={tm} burns={tb}", flush=True)
    print(f"DONE windows={len(ranges)} errors_total_windows={errs} sum_mints={tm} "
          f"sum_burns={tb} net={tm - tb}", flush=True)


def cmd_verify(addr, out_path, pins):
    """Per-pin check: net mint-burn up to the pin == archive totalSupply(pin).

    Windows are 10,000 blocks wide, so a pin usually falls inside one; that window's
    events are filtered by block number instead of being dropped whole."""
    recs = [json.loads(l) for l in open(out_path) if l.strip() and "error" not in json.loads(l)]
    recs.sort(key=lambda r: r["from"])
    ok = bad = 0
    for p in pins:
        net = 0
        for r in recs:
            if r["to"] <= p:
                net += sum(int(e["value"]) * (1 if e["kind"] == "mint" else -1 if e["kind"] == "burn" else 0)
                           for e in r["events"])
            elif r["from"] <= p:
                net += sum(int(e["value"]) * (1 if e["kind"] == "mint" else -1 if e["kind"] == "burn" else 0)
                           for e in r["events"] if e["blk"] <= p)
        r = rpc("eth_call", [{"to": addr, "data": "0x18160ddd"}, hex(p)])
        supply = int(r["result"], 16) if "result" in r else None
        if supply is None:
            print(f"pin {p} CALL_ERROR {str(r)[:120]}", flush=True)
            bad += 1
            continue
        d = supply - net
        ok += d == 0
        bad += d != 0
        print(f"pin {p} net={net} supply={supply} diff={d}", flush=True)
    print(f"VERIFY pins={len(pins)} exact={ok} mismatch={bad}", flush=True)


if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "deploy":
        cmd_deploy(sys.argv[2], int(sys.argv[3]), int(sys.argv[4]))
    elif mode == "ledger":
        w = int(sys.argv[6]) if len(sys.argv) > 6 else 4
        cmd_ledger(sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5], w)
    elif mode == "verify":
        cmd_verify(sys.argv[2], sys.argv[3], [int(x) for x in sys.argv[4:]])
    else:
        raise SystemExit(__doc__)
