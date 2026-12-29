#!/usr/bin/env python3
"""S83 / s56: finish the legacy stETH close-delta census (the 93 blocks s55 lost to HTTP 429).

Same measurement as legacy-close-delta.py but with a 4-call pin instead of 7:
the legacy era needs neither the lens (reverts IPOR_017) nor the open-swap book
(getBalancesForOpenSwap answers but nothing in the close-delta identity uses it).
Remaining per pin: block timestamp (for the oracle price), soap indicators,
calculateAccruedIbtPrice, treasury.getLiquidityPoolBalance.

Transport: JSON-RPC batches of 3 (eth.drpc.org rejects >3 with {"code":31}),
endpoint rotation, 3 threads, per-close retry, and an append-only JSONL output
that is also the resume log (a re-run skips blocks already measured).

Read-only: eth_getBlockByNumber / eth_call only.

  NYX_OUT=<file.jsonl> python3 legacy-close-delta2.py closes <blocks.txt>
  NYX_OUT=<file.jsonl> python3 legacy-close-delta2.py stats  <rows.jsonl> [more.jsonl ...]
"""
import importlib.util
import json
import os
import sys
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("soapmod", os.path.join(HERE, "legacy-numerator-soap.py"))
soapmod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(soapmod)

ENDPOINTS = [e for e in os.environ.get(
    "NYX_RPCS",
    "https://eth.drpc.org,https://rpc.mevblocker.io,https://eth-mainnet.public.blastapi.io"
).split(",") if e]
BATCH = int(os.environ.get("NYX_BATCH", "3"))
_lock = threading.Lock()
_rr = {"i": 0}


def _pick():
    with _lock:
        e = ENDPOINTS[_rr["i"] % len(ENDPOINTS)]
        _rr["i"] += 1
        return e


def batch_post(reqs, tries=6):
    """POST a list of JSON-RPC requests (<= BATCH) and return results in order."""
    out = [None] * len(reqs)
    pending = list(range(len(reqs)))
    last = None
    for attempt in range(tries):
        if not pending:
            break
        payload = [dict(reqs[i], id=i) for i in pending]
        body = json.dumps(payload).encode()
        ep = _pick()
        req = urllib.request.Request(ep, body, {"content-type": "application/json",
                                                "user-agent": "nyx-readonly/1.0"})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                res = json.load(r)
            if isinstance(res, dict):
                res = [res]
            got = {}
            for item in res:
                if "result" in item:
                    got[item["id"]] = item["result"]
                else:
                    last = RuntimeError(str(item.get("error")))
            pending = [i for i in pending if i not in got]
            for i, v in got.items():
                out[i] = v
            if pending:
                time.sleep(1.0 * (attempt + 1))
        except Exception as e:
            last = e
            time.sleep(1.5 * (attempt + 1))
    if pending:
        raise RuntimeError(f"batch incomplete ({len(pending)} of {len(reqs)}): {last}")
    return out


def _words(raw, n=None):
    w = soapmod.words(raw, n)
    if w is None:
        raise RuntimeError("empty/revert result")
    return w


def measure4(blk):
    """ts, soap indicators, ibt price, GLPB for one block in 2 POSTs (3 + 1)."""
    ibt_sel = soapmod.sel("calculateAccruedIbtPrice(address,uint256)")
    si_req = {"jsonrpc": "2.0", "method": "eth_call",
              "params": [{"to": soapmod.STOR, "data": "0xcab41820"}, hex(blk)]}
    gp_req = {"jsonrpc": "2.0", "method": "eth_call",
              "params": [{"to": soapmod.ST_TRE, "data": soapmod.sel("getLiquidityPoolBalance()")},
                         hex(blk)]}
    ts_req = {"jsonrpc": "2.0", "method": "eth_getBlockByNumber", "params": [hex(blk), False]}
    si_raw, gp_raw, hdr = batch_post([si_req, gp_req, ts_req])
    ts = int(hdr["timestamp"], 16)
    ibt_req = {"jsonrpc": "2.0", "method": "eth_call",
               "params": [{"to": soapmod.ORACLE,
                           "data": ibt_sel + soapmod.STETH.lower()[2:].rjust(64, "0") + f"{ts:064x}"},
                          hex(blk)]}
    ibt_raw, = batch_post([ibt_req])
    soaps = _words(si_raw, 10)
    si_pf, si_rf = soaps[0:5], soaps[5:10]
    ibt = _words(ibt_raw, 1)[0]
    glpb = _words(gp_raw, 1)[0]
    pf, rf = soapmod.soap_legs(si_pf, si_rf, ts, ibt)
    soap = pf + rf
    return {"blk": blk, "ts": ts, "si_pf": si_pf, "si_rf": si_rf, "ibt": ibt,
            "glpb": glpb, "soap_pf": pf, "soap_rf": rf, "soap": soap,
            "n": glpb - soap}


def one(b, tries=3):
    last = None
    for attempt in range(tries):
        try:
            m1, m0, mp1 = measure4(b - 1), measure4(b), measure4(b + 1)
            break
        except Exception as e:
            last = e
            time.sleep(2.0 * (attempt + 1))
    else:
        return {"blk": b, "error": str(last)}
    dglpb = m0["glpb"] - m1["glpb"]
    dsoap = m0["soap"] - m1["soap"]
    return {
        "blk": b,
        "glpb_b": m1["glpb"], "glpb_a": m0["glpb"],
        "soap_b": m1["soap"], "soap_a": m0["soap"],
        "dglpb": dglpb, "dsoap": dsoap, "dn": m0["n"] - m1["n"],
        "dglpb_drift": mp1["glpb"] - m0["glpb"],
        "dsoap_drift": mp1["soap"] - m0["soap"],
        "n_b": m1["n"], "n_a": m0["n"],
        "ppm_b": -m1["soap"] * 10 ** 6 // m1["n"] if m1["n"] else None,
        "ppm_a": -m0["soap"] * 10 ** 6 // m0["n"] if m0["n"] else None,
    }


def _done(path):
    seen = set()
    if os.path.exists(path):
        for line in open(path):
            line = line.strip()
            if not line:
                continue
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                continue
            if "error" not in r:
                seen.add(r["blk"])
    return seen


def cmd_closes(path):
    blocks = [int(x) for x in open(path).read().split() if x.strip()]
    out_path = os.environ["NYX_OUT"]
    done = _done(out_path)
    todo = [b for b in blocks if b not in done]
    print(f"# closes={len(blocks)} already_done={len(done & set(blocks))} todo={len(todo)}", flush=True)
    out = open(out_path, "a", buffering=1)
    ok = err = 0
    with ThreadPoolExecutor(max_workers=int(os.environ.get("NYX_THREADS", "3"))) as ex:
        futs = {ex.submit(one, b): b for b in todo}
        for f in as_completed(futs):
            r = f.result()
            out.write(json.dumps(r) + "\n")
            if "error" in r:
                err += 1
                print(f"{r['blk']} ERROR {r['error']}", flush=True)
            else:
                ok += 1
                print(f"{r['blk']} dglpb={r['dglpb']} dsoap={r['dsoap']} dn={r['dn']} "
                      f"ppm {r['ppm_b']}->{r['ppm_a']}", flush=True)
    print(f"# run ok={ok} error={err} total_rows={len(_done(out_path))}", flush=True)
    return 0 if err == 0 else 1


ROW_RE = None


def parse_text(paths):
    """Convert legacy-close-delta.py text rows into this harness's JSONL schema.

    The s55 text row carries glpb_b->glpb_a and soap_b->soap_a, so N_a = glpb_a - soap_a
    is exact and no re-measurement is needed to merge the two runs.
    """
    import re
    pat = re.compile(
        r"^(?P<blk>\d+) book .*? glpb (?P<gb>\d+)->(?P<ga>\d+) dglpb=(?P<dg>-?\d+) "
        r"soap (?P<sb>-?\d+)->(?P<sa>-?\d+) dsoap=(?P<ds>-?\d+) dn=(?P<dn>-?\d+) "
        r"drift dglpb=(?P<dgd>-?\d+) dsoap=(?P<dsd>-?\d+) ppm (?P<pb>-?\d+)->(?P<pa>-?\d+)")
    rows = []
    for p in paths:
        for line in open(p):
            m = pat.match(line.strip())
            if not m:
                continue
            g = {k: int(v) for k, v in m.groupdict().items()}
            n_a, n_b = g["ga"] - g["sa"], g["gb"] - g["sb"]
            rows.append({
                "blk": g["blk"], "glpb_b": g["gb"], "glpb_a": g["ga"],
                "soap_b": g["sb"], "soap_a": g["sa"],
                "dglpb": g["dg"], "dsoap": g["ds"], "dn": g["dn"],
                "dglpb_drift": g["dgd"], "dsoap_drift": g["dsd"],
                "n_b": n_b, "n_a": n_a,
                "ppm_b": -g["sb"] * 10 ** 6 // n_b if n_b else None,
                "ppm_a": -g["sa"] * 10 ** 6 // n_a if n_a else None,
                "src": os.path.basename(p),
            })
    return rows


def cmd_merge(out_path, jsonl_paths, text_paths):
    rows = {}
    for p in jsonl_paths:
        for line in open(p):
            line = line.strip()
            if not line:
                continue
            r = json.loads(line)
            if "error" not in r:
                rows[r["blk"]] = r
    for r in parse_text(text_paths):
        rows.setdefault(r["blk"], r)
    with open(out_path, "w") as f:
        for b in sorted(rows):
            f.write(json.dumps(rows[b]) + "\n")
    print(f"# merged {len(rows)} closes -> {out_path}")
    return 0


def cmd_stats(paths):
    rows = []
    for p in paths:
        for line in open(p):
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    rows = [r for r in rows if "error" not in r]
    rows.sort(key=lambda r: r["blk"])
    n = len(rows)
    print(f"closes_measured {n}")
    print(f"unique_blocks {len({r['blk'] for r in rows})}")
    same_sign = sum(1 for r in rows if (r["dglpb"] > 0) == (r["dsoap"] > 0) and r["dglpb"] and r["dsoap"])
    print(f"dglpb_zero {sum(1 for r in rows if r['dglpb'] == 0)} "
          f"dsoap_zero {sum(1 for r in rows if r['dsoap'] == 0)} same_sign {same_sign}")

    def q(vals, p):
        vals = sorted(vals)
        return vals[min(len(vals) - 1, int(p * len(vals)))] if vals else None

    ratios = [abs(r["dsoap"]) / abs(r["dglpb"]) for r in rows if r["dglpb"]]
    print(f"ratio |dsoap|/|dglpb| p10 {q(ratios,0.10):.6f} p50 {q(ratios,0.50):.6f} "
          f"p90 {q(ratios,0.90):.6f} max {max(ratios):.6f}")
    ppm = [abs(r["dn"]) * 10 ** 6 // r["n_a"] for r in rows if r["n_a"]]
    print(f"|dN|/N ppm p50 {q(ppm,0.50)} p90 {q(ppm,0.90)} p99 {q(ppm,0.99)} "
          f"max {max(ppm)} @{max(rows, key=lambda r: abs(r['dn']) * 10 ** 6 // r['n_a'])['blk']}")
    drift = sorted((abs(r["dsoap"]) / max(abs(r["dsoap_drift"]), 1), r["blk"]) for r in rows)
    print(f"|dsoap_close|/|dsoap_drift| p10 {q([d[0] for d in drift],0.10):.3g} "
          f"p50 {q([d[0] for d in drift],0.50):.3g} min {drift[0][0]:.3g}@{drift[0][1]}")
    over = [r for r in rows if r["ppm_a"] is not None and r["ppm_a"] > 5000]
    under = [r for r in rows if r["ppm_a"] is not None and r["ppm_a"] < -5000]
    print(f"over_fee_overpay {len(over)} over_fee_underpay {len(under)}")
    worst = max(rows, key=lambda r: r["ppm_a"] if r["ppm_a"] is not None else -10 ** 9)
    print(f"worst_overpay {worst['ppm_a']} ppm @{worst['blk']} soap_a={worst['soap_a']} n_a={worst['n_a']}")
    worst_u = min(rows, key=lambda r: r["ppm_a"] if r["ppm_a"] is not None else 10 ** 9)
    print(f"worst_underpay {worst_u['ppm_a']} ppm @{worst_u['blk']}")
    print(f"n_range {min(r['n_a'] for r in rows)} .. {max(r['n_a'] for r in rows)}")
    return 0


def main(argv):
    if len(argv) >= 3 and argv[1] == "closes":
        return cmd_closes(argv[2])
    if len(argv) >= 3 and argv[1] == "stats":
        return cmd_stats(argv[2:])
    if len(argv) >= 4 and argv[1] == "merge":
        # merge <out.jsonl> <jsonl...> -- <text...>
        rest = argv[3:]
        cut = rest.index("--") if "--" in rest else len(rest)
        return cmd_merge(argv[2], rest[:cut], rest[cut + 1:])
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
