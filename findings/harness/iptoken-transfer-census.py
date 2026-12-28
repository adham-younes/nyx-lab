#!/usr/bin/env python3
"""Full-life Transfer/Mint/Burn census WITH topics+data over the 4 in-scope ipTokens.

Answers what S59's topic0-only artifact could not (M-204): every historical ipToken
movement is persisted with from/to/value, so the mint/burn ledger and the holder set
can be reconciled against totalSupply and balanceOf at head.

Stages:
  census    <start> <end> <out.jsonl> [batch]   OR-filter [Transfer,Mint,Burn]
  holders   <out.jsonl> <balances.json>          balanceOf + totalSupply at head
  reconcile <out.jsonl> <balances.json>          ledger vs chain, per token and per owner

Read-only: eth_getLogs + eth_call only.

RPC (M-208/M-214): deep logs -> rpc.mevblocker.io (10k windows, 20 per POST);
head eth_call -> ethereum-rpc.publicnode.com.

Usage:
  python3 iptoken-transfer-census.py census 15340000 26725511 out.jsonl 20
"""
import json, os, sys, time, urllib.request, urllib.error, importlib.util
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location(
    "census", os.path.join(HERE, "scope-full-life-event-census.py"))
C = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(C)
sig_hash = C.sig_hash

LOGS_RPC = os.environ.get("LOGS_RPC", "https://rpc.mevblocker.io")
CALL_RPC = os.environ.get("CALL_RPC", "https://ethereum-rpc.publicnode.com")
WINDOW = int(os.environ.get("WINDOW", "10000"))

IPTOKENS = {
    "0x7c0e72f431fd69560d951e4c04a4de3657621a88": "ipUSDC",
    "0x9bd2177027edee300dc9f1fb88f24db6e5e1edc6": "ipUSDT",
    "0xc40431b6c510aeb45fbb5e21e40d49f12b0c1f0c": "ipstETH",
    "0xac5b04988bc71bee96f8d93040777db3ef166125": "ipweETH",
}
SCOPE_LABEL = {a.lower(): n for a, n, _ in C.SCOPE}
TRANSFER = sig_hash("Transfer(address,address,uint256)")
MINT = sig_hash("Mint(address,uint256)")
BURN = sig_hash("Burn(address,uint256)")
TOPIC = {TRANSFER: "Transfer", MINT: "Mint", BURN: "Burn"}
BALANCE_OF = sig_hash("balanceOf(address)")[:10]
TOTAL_SUPPLY = sig_hash("totalSupply()")[:10]
ZERO = "0x" + "0" * 40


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
            if e.code == 429 or e.code >= 500:
                time.sleep(min(30, 1.5 * (2 ** i)))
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


def cmd_census(start, end, out, batch=20):
    start, end, batch = int(start), int(end), int(batch)
    covered, logs = load_done(out)
    windows = [(b, min(b + WINDOW - 1, end)) for b in range(start, end + 1, WINDOW)]
    pending = [w for w in windows if w[0] not in covered]
    print(f"windows total={len(windows)} done={len(windows)-len(pending)} "
          f"pending={len(pending)} batch={batch} window={WINDOW}", flush=True)
    fh = open(out, "a")
    k, i, fails, t0 = batch, 0, 0, time.time()
    while i < len(pending):
        chunk = pending[i:i + k]
        payload = [{"jsonrpc": "2.0", "id": j, "method": "eth_getLogs",
                    "params": [{"address": sorted(IPTOKENS),
                                "topics": [[TRANSFER, MINT, BURN]],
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
                fh.write(json.dumps({"kind": "log", "log": {
                    "a": lg["address"].lower(),
                    "blk": int(lg["blockNumber"], 16),
                    "tx": lg["transactionHash"],
                    "idx": int(lg["logIndex"], 16),
                    "topics": lg["topics"],
                    "data": lg["data"],
                    "removed": lg.get("removed", False)}}) + "\n")
            fh.write(json.dumps({"kind": "window", "from": a, "to": b,
                                 "n": len(got)}) + "\n")
        fh.flush()
        i += k
        pending = retry + pending[i:] if retry else pending
        i = 0 if retry else i
        if not retry:
            time.sleep(0.1)
        if k < batch and not retry:
            k = min(batch, k * 2)
        if (len(pending) - i) % 400 < k and i < len(pending):
            print(f"  remaining {len(pending)-i} elapsed={time.time()-t0:.0f}s "
                  f"k={k} fails={fails}", flush=True)
    fh.close()
    covered, logs = load_done(out)
    print(f"DONE windows_done={len(covered)}/{len(windows)} logs={len(logs)} "
          f"elapsed={time.time()-t0:.0f}s fails={fails}", flush=True)


def decode(lg):
    """-> (event, from, to, value) with from/to None where the event has no such field."""
    t0 = lg["topics"][0]
    ev = TOPIC.get(t0, "?")
    val = int(lg["data"], 16) if lg["data"] not in ("", "0x") else 0
    if ev == "Transfer":
        return ev, "0x" + lg["topics"][1][-40:], "0x" + lg["topics"][2][-40:], val
    if ev in ("Mint", "Burn"):
        return ev, "0x" + lg["topics"][1][-40:], None, val
    return ev, None, None, val


def cmd_holders(census, out):
    _, logs = load_done(census)
    owners = set()
    for lg in logs:
        if lg.get("removed") or lg["a"] not in IPTOKENS:
            continue
        ev, f, t, _ = decode(lg)
        for x in (f, t):
            if x and x != ZERO:
                owners.add(x)
    owners = sorted(owners)
    print(f"unique addresses seen = {len(owners)}", flush=True)
    supply = {}
    for tok, name in IPTOKENS.items():
        r = rpc(CALL_RPC, {"jsonrpc": "2.0", "id": 1, "method": "eth_call",
                           "params": [{"to": tok, "data": TOTAL_SUPPLY}, "latest"]})
        supply[tok] = int(r["result"], 16)
        print(f"  totalSupply {name} = {supply[tok]}", flush=True)
    bal = {}
    k = 40
    for tok in IPTOKENS:
        rows = {}
        for i in range(0, len(owners), k):
            chunk = owners[i:i + k]
            payload = [{"jsonrpc": "2.0", "id": j, "method": "eth_call",
                        "params": [{"to": tok,
                                    "data": BALANCE_OF + o[2:].rjust(64, "0")}, "latest"]}
                       for j, o in enumerate(chunk)]
            resp = rpc(CALL_RPC, payload)
            by_id = {r["id"]: r for r in (resp if isinstance(resp, list) else [resp])}
            for j, o in enumerate(chunk):
                r = by_id.get(j, {})
                rows[o] = int(r["result"], 16) if "result" in r else None
        bal[tok] = rows
        s = sum(v for v in rows.values() if v)
        print(f"  sum(balanceOf over {len(owners)} addrs) {IPTOKENS[tok]} = {s} "
              f"(totalSupply {supply[tok]}, delta {s - supply[tok]})", flush=True)
    with open(out, "w") as f:
        json.dump({"owners": owners, "supply": supply, "balances": bal}, f)


def cmd_reconcile(census, balances):
    _, logs = load_done(census)
    d = json.load(open(balances))
    bal = d["balances"]
    per_tok = defaultdict(lambda: {"mint": 0, "burn": 0, "transfer": 0,
                                   "mint_n": 0, "burn_n": 0, "transfer_n": 0})
    ledger = defaultdict(lambda: defaultdict(int))   # tok -> owner -> net from events
    for lg in sorted(logs, key=lambda x: (x["blk"], x["idx"])):
        if lg.get("removed") or lg["a"] not in IPTOKENS:
            continue
        tok = lg["a"]
        ev, f, t, v = decode(lg)
        p = per_tok[tok]
        if ev == "Transfer":
            p["transfer"] += v
            p["transfer_n"] += 1
            # A mint/burn emits BOTH an ERC20 Transfer with a 0x0 leg AND a
            # Mint/Burn event; the Mint/Burn branch owns those, so a zero-legged
            # Transfer must not move the ledger again.
            if f != ZERO and t != ZERO:
                ledger[tok][f] -= v
                ledger[tok][t] += v
        elif ev == "Mint":
            p["mint"] += v
            p["mint_n"] += 1
            ledger[tok][f] += v
        elif ev == "Burn":
            p["burn"] += v
            p["burn_n"] += 1
            ledger[tok][f] -= v
    print(f"{'token':9} {'mint_n':>7} {'burn_n':>7} {'xfer_n':>7} "
          f"{'mint-burn':>24} {'totalSupply':>24} {'delta':>6}")
    worst = 0
    for tok, name in IPTOKENS.items():
        p = per_tok[tok]
        net = p["mint"] - p["burn"]
        ts = d["supply"][tok]
        delta = net - ts
        worst = max(worst, abs(delta))
        print(f"{name:9} {p['mint_n']:7} {p['burn_n']:7} {p['transfer_n']:7} "
              f"{net:24} {ts:24} {delta:6}")
    print(f"\nmax |mint-burn - totalSupply| = {worst}")
    print("\nper-owner ledger vs balanceOf (mismatches only):")
    bad = 0
    for tok, name in IPTOKENS.items():
        for o, net in ledger[tok].items():
            if o == ZERO:
                continue
            on_chain = bal[tok].get(o)
            if on_chain is None:
                print(f"  {name} {o}: ledger {net} balance UNREAD")
                bad += 1
            elif on_chain != net:
                print(f"  {name} {o}: ledger {net} != balance {on_chain} "
                      f"(delta {on_chain - net})")
                bad += 1
    print(f"owner mismatches = {bad}")
    print("\ncurrent holders (balanceOf > 0 at head):")
    tot = defaultdict(int)
    for tok, name in IPTOKENS.items():
        nz = sorted(((o, v) for o, v in bal[tok].items() if v), key=lambda x: -x[1])
        print(f"  {name}: {len(nz)} holders, sum {sum(v for _, v in nz)}")
        for o, v in nz[:12]:
            lbl = SCOPE_LABEL.get(o, "")
            print(f"    {o} {v}{('  [' + lbl + ']') if lbl else ''}")
        if len(nz) > 12:
            print(f"    ... {len(nz)-12} more")
        for o, v in nz:
            tot[o] += 1
    print("\naddresses holding >1 ipToken:", sum(1 for o, c in tot.items() if c > 1))


ROUTER = "0x16d104009964e694761C0bf09d7Be49B7E3C26fd"
ASSETS = {
    "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48": ("USDC", "0x7c0e72f431fd69560d951e4c04a4de3657621a88"),
    "0xdAC17F958D2ee523a2206206994597C13D831ec7": ("USDT", "0x9bd2177027edee300dc9f1fb88f24db6e5e1edc6"),
    "0xae7ab96520DE3A18E5e111B5EaAb095312D7fE84": ("stETH", "0xc40431b6c510aeb45fbb5e21e40d49f12b0c1f0c"),
    "0xCd5fE23C85820F7B72D0926FC9b05b43E359b7ee": ("weETH", "0xac5b04988bc71bee96f8d93040777db3ef166125"),
}
GET_AMM_BALANCE = sig_hash("getAmmBalance(address)")[:10]


def cmd_backing():
    """Per pool: the router lens' `lp` bucket (wad) vs ipToken.totalSupply (wad)."""
    print(f"{'asset':7} {'lp_bucket(wad)':>26} {'totalSupply(wad)':>26} {'lp-supply':>24}")
    for asset, (name, ip) in ASSETS.items():
        r = rpc(CALL_RPC, {"jsonrpc": "2.0", "id": 1, "method": "eth_call",
                           "params": [{"to": ROUTER,
                                       "data": GET_AMM_BALANCE + asset[2:].lower().rjust(64, "0")},
                                      "latest"]})
        if "result" not in r:
            print(f"{name:7} REVERT {r.get('error')}")
            continue
        words = [int(r["result"][2:][i:i + 64], 16) for i in range(0, len(r["result"]) - 2, 64)]
        lp = words[2]
        r2 = rpc(CALL_RPC, {"jsonrpc": "2.0", "id": 2, "method": "eth_call",
                            "params": [{"to": ip, "data": TOTAL_SUPPLY}, "latest"]})
        ts = int(r2["result"], 16)
        print(f"{name:7} {lp:26} {ts:26} {lp - ts:24}  "
              f"{'BACKED' if lp >= ts else 'DEFICIT'}")


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "census":
        cmd_census(*sys.argv[2:6])
    elif cmd == "holders":
        cmd_holders(sys.argv[2], sys.argv[3])
    elif cmd == "reconcile":
        cmd_reconcile(sys.argv[2], sys.argv[3])
    elif cmd == "backing":
        cmd_backing()
    else:
        raise SystemExit(__doc__)
