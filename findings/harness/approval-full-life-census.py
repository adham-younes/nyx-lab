#!/usr/bin/env python3
"""Full-life Approval census WITH topics+data over the 4 in-scope ipTokens (read-only).

Replaces the S59 artifact, which kept only {a, t0, n_topics, blk, tx} and therefore
discarded owner/spender/value (M-204). This harness persists topics[0..3] + data +
logIndex, checkpoints per batch, and can resume. Second stage reads live allowance
at head for every (token, owner, spender) triple seen.

RPC routing (M-208): archive/deep logs -> gateway.tenderly.co/public/mainnet
(1,500-block cap, 429 under load); head eth_call -> ethereum-rpc.publicnode.com.

Usage:
  python3 approval-full-life-census.py census <start> <end> <out.jsonl> [batch]
  python3 approval-full-life-census.py live   <out.jsonl> <out.json>
  python3 approval-full-life-census.py report <out.jsonl> <live.json>
"""
import json, os, sys, time, urllib.request, urllib.error, importlib.util

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location(
    "census", os.path.join(HERE, "scope-full-life-event-census.py"))
C = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(C)
keccak256, sig_hash = C.keccak256, C.sig_hash

LOGS_RPC = os.environ.get("LOGS_RPC", "https://gateway.tenderly.co/public/mainnet")
CALL_RPC = "https://ethereum-rpc.publicnode.com"
WINDOW = int(os.environ.get("WINDOW", "1500"))

IPTOKENS = {
    "0x7c0e72f431fd69560d951e4c04a4de3657621a88": "ipUSDC",
    "0x9bd2177027edee300dc9f1fb88f24db6e5e1edc6": "ipUSDT",
    "0xc40431b6c510aeb45fbb5e21e40d49f12b0c1f0c": "ipstETH",
    "0xac5b04988bc71bee96f8d93040777db3ef166125": "ipweETH",
}
SCOPE = {a.lower() for a, _, _ in C.SCOPE}
APPROVAL = sig_hash("Approval(address,address,uint256)")
ALLOWANCE_SEL = sig_hash("allowance(address,address)")[:10]
TOKEN_ADDR = set(IPTOKENS)


def rpc(url, payload, tries=8, timeout=90):
    body = json.dumps(payload).encode()
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, data=body,
                                         headers={"content-type": "application/json",
                                                  "User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=timeout) as f:
                return json.load(f)
        except urllib.error.HTTPError as e:
            last = f"HTTP {e.code}"
            if e.code == 429:
                time.sleep(min(30, 1.5 * (2 ** i)))
                continue
            if e.code >= 500:
                time.sleep(1 + i)
                continue
            raise RuntimeError(f"{url} {last}")
        except Exception as e:
            last = f"{type(e).__name__}: {e}"
            time.sleep(1 + i)
    raise RuntimeError(f"{url} failed: {last}")


def load_done(path):
    covered, logs = set(), []
    if not os.path.exists(path):
        return covered, logs
    with open(path) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            rec = json.loads(line)
            if rec.get("kind") == "window":
                covered.add(rec["from"])
            elif rec.get("kind") == "log":
                logs.append(rec["log"])
    return covered, logs


def cmd_census(start, end, out, batch=10):
    start, end, batch = int(start), int(end), int(batch)
    covered, logs = load_done(out)
    windows = [(b, min(b + WINDOW - 1, end)) for b in range(start, end + 1, WINDOW)]
    pending = [w for w in windows if w[0] not in covered]
    print(f"windows total={len(windows)} done={len(windows)-len(pending)} "
          f"pending={len(pending)} batch={batch}", flush=True)
    fh = open(out, "a")
    k, i, fails, t0 = batch, 0, 0, time.time()
    while i < len(pending):
        chunk = pending[i:i + k]
        payload = [{"jsonrpc": "2.0", "id": j,
                    "method": "eth_getLogs",
                    "params": [{"address": sorted(TOKEN_ADDR),
                                "topics": [APPROVAL],
                                "fromBlock": hex(a), "toBlock": hex(b)}]}
                   for j, (a, b) in enumerate(chunk)]
        try:
            resp = rpc(LOGS_RPC, payload, tries=3)
        except Exception as e:
            fails += 1
            k = max(1, k // 2)
            time.sleep(5)
            print(f"  batch error ({e}); k -> {k} fails={fails}", flush=True)
            if fails > 60:
                raise
            continue
        by_id = {r["id"]: r for r in (resp if isinstance(resp, list) else [resp])}
        retry = []
        for j, (a, b) in enumerate(chunk):
            r = by_id.get(j, {})
            if "error" in r:
                retry.append((a, b))
                fails += 1
                continue
            got = r.get("result", [])
            for lg in got:
                rec = {"kind": "log", "log": {
                    "a": lg["address"].lower(),
                    "blk": int(lg["blockNumber"], 16),
                    "tx": lg["transactionHash"],
                    "idx": int(lg["logIndex"], 16),
                    "topics": lg["topics"],
                    "data": lg["data"],
                    "removed": lg.get("removed", False)}}
                fh.write(json.dumps(rec) + "\n")
            fh.write(json.dumps({"kind": "window", "from": a, "to": b,
                                 "n": len(got)}) + "\n")
        fh.flush()
        i += k
        if retry:
            pending = retry + pending[i:]
            i = 0
        else:
            time.sleep(0.12)
        if k < batch and not retry:
            k = min(batch, k * 2)
        if len(pending) - i and (len(pending) - i) % 500 < k:
            el = time.time() - t0
            print(f"  remaining {len(pending)-i} elapsed={el:.0f}s k={k} fails={fails}",
                  flush=True)
    fh.close()
    covered, logs = load_done(out)
    print(f"DONE windows_done={len(covered)}/{len(windows)} logs={len(logs)} "
          f"elapsed={time.time()-t0:.0f}s fails={fails}", flush=True)


def cmd_live(census, out):
    _, logs = load_done(census)
    seen = set()
    for lg in logs:
        if lg.get("removed"):
            continue
        tok = lg["a"]
        if tok not in IPTOKENS:
            continue
        tps = lg["topics"]
        if len(tps) < 3:
            continue
        owner = "0x" + tps[1][-40:]
        spender = "0x" + tps[2][-40:]
        seen.add((tok, owner, spender))
    triples = sorted(seen)
    print(f"unique (token,owner,spender) = {len(triples)}", flush=True)
    rows = []
    k = 40
    for i in range(0, len(triples), k):
        chunk = triples[i:i + k]
        payload = [{"jsonrpc": "2.0", "id": j, "method": "eth_call",
                    "params": [{"to": tok,
                                "data": ALLOWANCE_SEL + owner[2:].rjust(64, "0")
                                        + spender[2:].rjust(64, "0")}, "latest"]}
                   for j, (tok, owner, spender) in enumerate(chunk)]
        resp = rpc(CALL_RPC, payload)
        by_id = {r["id"]: r for r in (resp if isinstance(resp, list) else [resp])}
        for j, (tok, owner, spender) in enumerate(chunk):
            r = by_id.get(j, {})
            val = int(r["result"], 16) if "result" in r else None
            rows.append({"token": tok, "token_name": IPTOKENS[tok],
                         "owner": owner, "spender": spender,
                         "allowance": val,
                         "err": r.get("error")})
    with open(out, "w") as f:
        json.dump({"count": len(rows), "rows": rows}, f, indent=1)
    nz = [r for r in rows if r["allowance"]]
    print(f"live non-zero allowances = {len(nz)}", flush=True)
    for r in nz:
        tag = "IN-SCOPE-SPENDER" if r["spender"] in SCOPE else ""
        print(f"  {r['token_name']} owner={r['owner']} spender={r['spender']} "
              f"allow={r['allowance']} {tag}", flush=True)


def cmd_report(census, live):
    _, logs = load_done(census)
    from collections import Counter
    per_tok, owners, spenders, pairs = Counter(), set(), set(), set()
    zero = "0x" + "0" * 40
    for lg in logs:
        if lg.get("removed") or lg["a"] not in IPTOKENS:
            continue
        tps = lg["topics"]
        per_tok[IPTOKENS[lg["a"]]] += 1
        owners.add("0x" + tps[1][-40:])
        spenders.add("0x" + tps[2][-40:])
        pairs.add(("0x" + tps[1][-40:], "0x" + tps[2][-40:]))
    print("approval logs per token:", dict(per_tok), "total:", sum(per_tok.values()))
    print(f"unique owners={len(owners)} unique spenders={len(spenders)} pairs={len(pairs)}")
    print("spenders that are in-scope addresses:",
          sorted(s for s in spenders if s in SCOPE) or "none")
    print("zero-address spender rows:",
          sum(1 for lg in logs if lg.get("topics") and len(lg["topics"]) > 2
              and lg["topics"][2].endswith("0" * 40)))
    if os.path.exists(live):
        d = json.load(open(live))
        nz = [r for r in d["rows"] if r["allowance"]]
        print(f"live non-zero = {len(nz)} / {d['count']} triples")
        for r in nz:
            print(f"  {r['token_name']} {r['owner']} -> {r['spender']} = {r['allowance']}"
                  + ("  IN-SCOPE-SPENDER" if r["spender"] in SCOPE else ""))


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "census":
        cmd_census(*sys.argv[2:6])
    elif cmd == "live":
        cmd_live(sys.argv[2], sys.argv[3])
    elif cmd == "report":
        cmd_report(sys.argv[2], sys.argv[3])
    else:
        raise SystemExit(__doc__)
