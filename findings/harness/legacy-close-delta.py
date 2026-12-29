#!/usr/bin/env python3
"""S82 / s55: at each legacy stETH close, separate "the close moved the BALANCE" (dGLPB)
from "the close moved the INDICATORS" (dsoap), plus the direct indicator test (did the
closed notional leave the open-swap book / the soap totalNotional?).

Reuses the wei-exact ABDK-quad port from legacy-numerator-soap.py (S81/M-285).

Per close block b it measures b-1, b and b+1 and reports
  dGLPB_close = GLPB[b]   - GLPB[b-1]
  dsoap_close = soap[b]   - soap[b-1]
  dGLPB_drift = GLPB[b+1] - GLPB[b]        (post-close neighbour, the control)
  dsoap_drift = soap[b+1] - soap[b]
  dN_close    = N[b] - N[b-1]  ==  dGLPB_close - dsoap_close   (port identity control)
  book/totalNotional before -> after   (indicator movement, direct)
  ppm before -> after                  (does the close shrink or grow the mispricing?)

Read-only: eth_call / eth_getBlockByNumber only. Threaded across RPC endpoints.

  NYX_OUT=<file> python3 legacy-close-delta.py closes <blocks.txt>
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
    "NYX_RPCS", "https://eth.drpc.org,https://ethereum-rpc.publicnode.com").split(",") if e]
_local = threading.local()
_rr = {"i": 0}
_lock = threading.Lock()


def _pick():
    with _lock:
        e = ENDPOINTS[_rr["i"] % len(ENDPOINTS)]
        _rr["i"] += 1
        return e


def _post_fast(payload, tries=8):
    """soapmod._post with a short timeout and endpoint rotation (archive calls are slow)."""
    body = json.dumps(payload).encode()
    last = None
    for attempt in range(tries):
        ep = _pick()
        req = urllib.request.Request(ep, body, {"content-type": "application/json",
                                                "user-agent": "nyx-readonly/1.0"})
        try:
            with urllib.request.urlopen(req, timeout=25) as r:
                res = json.load(r)
            if isinstance(res, dict) and "error" in res and "result" not in res:
                last = RuntimeError(str(res["error"]))
                continue
            return res if isinstance(res, list) else [res]
        except Exception as e:
            last = e
            code = getattr(e, "code", None)
            if code in (429, 403, 502, 503, 504):
                time.sleep(2.0 * (attempt + 1))
    raise last


soapmod._post = _post_fast


def measure_ep(blk):
    return soapmod.measure(blk)


def ppm(d):
    return -d["soap"] * 10 ** 6 // d["n"] if d.get("n") else 0


def one(b):
    try:
        m1, m0, mp1 = measure_ep(b - 1), measure_ep(b), measure_ep(b + 1)
    except Exception as e:
        return {"blk": b, "error": str(e)}
    dglpb = m0["glpb"] - m1["glpb"]
    dsoap = m0["soap"] - m1["soap"]
    dglpb_dr = mp1["glpb"] - m0["glpb"]
    dsoap_dr = mp1["soap"] - m0["soap"]
    return {
        "blk": b,
        "book_b": m1["book"], "book_a": m0["book"], "book_p1": mp1["book"],
        "tn_b": (m1["si_pf"][1], m1["si_rf"][1]),
        "tn_a": (m0["si_pf"][1], m0["si_rf"][1]),
        "glpb_b": m1["glpb"], "glpb_a": m0["glpb"],
        "soap_b": m1["soap"], "soap_a": m0["soap"],
        "dglpb": dglpb, "dsoap": dsoap, "dn": m0["n"] - m1["n"],
        "dglpb_drift": dglpb_dr, "dsoap_drift": dsoap_dr,
        "ppm_b": ppm(m1), "ppm_a": ppm(m0), "n_a": m0["n"],
    }


def fmt_book(b):
    return "(" + ",".join(f"{w / 1e18:g}" for w in b) + ")"


def main(argv):
    if len(argv) < 3 or argv[1] != "closes":
        print(__doc__)
        return 2
    blocks = [int(x) for x in open(argv[2]).read().split() if x.strip()]
    out = open(os.environ.get("NYX_OUT", "/dev/stdout"), "a", buffering=1)
    rows = []
    with ThreadPoolExecutor(max_workers=int(os.environ.get("NYX_THREADS", "6"))) as ex:
        futs = {ex.submit(one, b): b for b in blocks}
        for f in as_completed(futs):
            r = f.result()
            if "error" in r:
                out.write(f"{r['blk']} ERROR {r['error']}\n")
                continue
            rows.append(r)
            out.write(
                f"{r['blk']} book {fmt_book(r['book_b'])}->{fmt_book(r['book_a'])} "
                f"tn {r['tn_b'][0] / 1e18:g}/{r['tn_b'][1] / 1e18:g}->{r['tn_a'][0] / 1e18:g}/{r['tn_a'][1] / 1e18:g} "
                f"glpb {r['glpb_b']}->{r['glpb_a']} dglpb={r['dglpb']} "
                f"soap {r['soap_b']}->{r['soap_a']} dsoap={r['dsoap']} dn={r['dn']} "
                f"drift dglpb={r['dglpb_drift']} dsoap={r['dsoap_drift']} "
                f"ppm {r['ppm_b']}->{r['ppm_a']}\n")

    def s(x):
        return "|" + x + "|"

    bal = [r for r in rows if s_abs(r["dglpb"]) > s_abs(r["dsoap"])]
    ind = [r for r in rows if s_abs(r["dsoap"]) >= s_abs(r["dglpb"])]
    out.write(f"# closes={len(rows)} dominant_BALANCE={len(bal)} dominant_INDICATOR={len(ind)}\n")
    # identity control
    worst = max(abs(r["dn"] - (r["dglpb"] - r["dsoap"])) for r in rows) if rows else 0
    out.write(f"# identity |dn-(dglpb-dsoap)| max = {worst}\n")
    # book / totalNotional movement
    bmov = sum(1 for r in rows if r["book_b"] != r["book_a"])
    tnmov = sum(1 for r in rows if r["tn_b"] != r["tn_a"])
    out.write(f"# book changed at {bmov}/{len(rows)} closes; totalNotional changed at {tnmov}/{len(rows)}\n")
    # did |soap| shrink (risk reduced) or grow?
    shrink = sum(1 for r in rows if abs(r["soap_a"]) < abs(r["soap_b"]))
    grow = sum(1 for r in rows if abs(r["soap_a"]) > abs(r["soap_b"]))
    out.write(f"# |soap| shrank at {shrink}, grew at {grow}, unchanged {len(rows) - shrink - grow}\n")
    # outlier ratio: close step vs post-close drift
    ratios = sorted((abs(r["dsoap"]) / max(abs(r["dsoap_drift"]), 1), r["blk"]) for r in rows)
    if ratios:
        out.write(f"# |dsoap_close|/|dsoap_drift| p10={ratios[len(ratios) // 10][0]:.3g} "
                  f"p50={ratios[len(ratios) // 2][0]:.3g} p90={ratios[9 * len(ratios) // 10][0]:.3g} "
                  f"max={ratios[-1][0]:.3g}@{ratios[-1][1]}\n")
    # ppm movement
    out.write(f"# worst |ppm| after = {max((abs(r['ppm_a']), r['blk']) for r in rows)}\n")
    return 0


def s_abs(x):
    return abs(x)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
