#!/usr/bin/env python3
"""Approval surface of the 12 in-scope IPOR addresses (read-only, offline + optional eth_call).

The full-life census (S59 / M-190) already logged 1,853 `Approval` events on 4 of the 12
in-scope addresses but nobody ever asked *who approved whom, for how much, and is any of it
still live*. That is the "token approval abuse" class: an in-scope contract that holds a live
allowance to a spender it does not control is a surface; a user allowance to a spender that is
not the protocol is not.

Input is the committed census, so the offline pass needs no network:

  python3 approval-surface-census.py offline <census.jsonl> <out.json>

With --rpc the same triples are verified live (allowance + spender code size):

  python3 approval-surface-census.py live <offline.json> <pin-block> <out.json>
"""
import json, os, sys, urllib.request

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from importlib.machinery import SourceFileLoader

census_mod = SourceFileLoader(
    "census", __file__.rsplit("/", 1)[0] + "/scope-full-life-event-census.py").load_module()
sig_hash = census_mod.sig_hash
keccak256 = census_mod.keccak256
SCOPE = census_mod.SCOPE
ADDRS = [a.lower() for a, _, _ in SCOPE]
LABEL = {a.lower(): n for a, n, _ in SCOPE}
RPC = os.environ.get("RPC", "https://ethereum-rpc.publicnode.com")
REVERT = "REVERT"

APPROVAL = sig_hash("Approval(address,address,uint256)")


def topic_addr(t):
    return "0x" + t[-40:]


def offline(path, out_path):
    assert sig_hash("Transfer(address,address,uint256)") == \
        "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef", "keccak selftest"
    logs = []
    windows = gaps = 0
    for line in open(path):
        w = json.loads(line)
        windows += 1
        gaps += 0 if w.get("ok") else 1
        logs.extend(w.get("logs") or [])

    approvals = [l for l in logs if l["topics"][0].lower() == APPROVAL]
    by_token = {}
    inscope_owner = {}
    external_owner = 0
    for l in approvals:
        tok = l["address"].lower()
        owner = topic_addr(l["topics"][1])
        spender = topic_addr(l["topics"][2])
        value = int(l["data"], 16) if l["data"] not in ("0x", "") else None
        blk = int(l["blockNumber"], 16)
        d = by_token.setdefault(tok, {"total": 0, "owners": set(), "spenders": set()})
        d["total"] += 1
        d["owners"].add(owner)
        d["spenders"].add(spender)
        if owner in ADDRS:
            key = (tok, owner, spender)
            r = inscope_owner.setdefault(key, {"count": 0, "first": blk, "last": blk, "last_value": None})
            r["count"] += 1
            r["first"] = min(r["first"], blk)
            r["last"] = max(r["last"], blk)
            r["last_value"] = value if value is not None else r["last_value"]
        else:
            external_owner += 1

    out = {
        "census_file": path,
        "windows": windows,
        "gaps": gaps,
        "logs_total": len(logs),
        "approval_topic0": APPROVAL,
        "approvals_total": len(approvals),
        "with_external_owner": external_owner,
        "with_in_scope_owner": len(approvals) - external_owner,
        "per_token": {tok: {"label": LABEL.get(tok, tok), "total": d["total"],
                            "owners": len(d["owners"]), "spenders": len(d["spenders"])}
                      for tok, d in sorted(by_token.items(), key=lambda kv: -kv[1]["total"])},
        "in_scope_owner_triples": [
            {"token": tok, "token_label": LABEL.get(tok, tok), "owner": owner,
             "owner_label": LABEL.get(owner, owner), "spender": sp, **r}
            for (tok, owner, sp), r in sorted(inscope_owner.items())],
        # every distinct spender seen on an approval BY a user, i.e. who the protocol asks users to trust
        "user_approval_spenders": sorted({topic_addr(l["topics"][2]) for l in approvals
                                          if topic_addr(l["topics"][1]) not in ADDRS}),
    }
    json.dump(out, open(out_path, "w"), indent=1)
    print(json.dumps({k: v for k, v in out.items()
                      if k not in ("in_scope_owner_triples", "user_approval_spenders")}, indent=1))
    print("in_scope_owner_triples:", len(out["in_scope_owner_triples"]))
    for t in out["in_scope_owner_triples"]:
        print("  ", t["token_label"], t["owner_label"], "->", t["spender"],
              "count", t["count"], "last", t["last"], "value", t["last_value"])
    print("user_approval_spenders:", len(out["user_approval_spenders"]))
    for s in out["user_approval_spenders"]:
        print("  ", s, LABEL.get(s, "<external>"))


def rpc(method, params, tries=6):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    for i in range(tries):
        try:
            req = urllib.request.Request(RPC, body, {"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=60) as r:
                d = json.loads(r.read())
            if "result" in d:
                return d["result"]
            if "error" in d:          # EVM revert: a fact, not a transport failure
                return REVERT
        except Exception:
            pass
    raise RuntimeError("rpc failed: " + method)


def call(to, data, block):
    res = rpc("eth_call", [{"to": to, "data": data}, hex(block)])
    return res


def u(res):
    if res in (None, "0x", REVERT):
        return 0
    return int(res, 16)


CFG_SEL = "0x"  # filled at import from keccak
CFG_SEL = census_mod.sig_hash("getAmmPoolServiceConfiguration(address)")[:10]


def asset_word(a):
    return a[2:].lower().rjust(64, "0")


def matrix(pin, out_path):
    """Live allowance matrix: owner = in-scope address, spender = candidate set, token = held asset."""
    TOKENS = {
        "USDC": "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48",
        "USDT": "0xdAC17F958D2ee523a2206206994597C13D831ec7",
        "DAI": "0x6B175474E89094C44Da98b954EedeAC495271d0F",
        "stETH": "0xae7ab96520DE3A18E5e111B5eaAb095312D7fE84",
        "weETH": "0xCd5fE23C85820F7B72D0926FC9b05b43E359b7ee",
        "WETH": "0xC02aaA39b223FE8D0A0e5C4F27eAD9083C756Cc2",
        "ipUSDC": "0x7c0e72f431FD69560D951e4C04A4de3657621a88",
        "ipUSDT": "0x9Bd2177027edEE300DC9F1fb88F24DB6e5e1edC6",
        "ipstETH": "0xc40431b6C510AeB45Fbb5e21E40D49F12b0c1F0c",
        "ipweETH": "0xaC5B04988BC71bEE96f8D93040777Db3ef166125",
    }
    spenders = {a: LABEL[a] for a in ADDRS}
    spenders["0xb8a451107a9f87fde481d4d686247d6e43ed715e"] = "AM-stETH-vault(out-of-scope)"
    spenders["0x087b40429637f5366175b1c9379613b01d00a860"] = "AM-weETH-vault(out-of-scope)"
    spenders["0x" + "0" * 40] = "zero-address(sanity)"
    # every AM the in-scope treasuries themselves report
    # every AM the pools services themselves are wired to (authoritative spender source)
    POOLS_SERVICE = {
        "USDC": "0x912AE5D95BD86F4aE6E580a0fA14A124C998f337",
        "USDT": "0x912AE5D95BD86F4aE6E580a0fA14A124C998f337",
        "DAI": "0x912AE5D95BD86F4aE6E580a0fA14A124C998f337",
        "stETH": "0x0ccccdc5b809c71ce5cd298907aad117513ab361",
        "weETH": "0x6966defb920d4d0aa8886feddc7f84e1b1c5a318",
    }
    am_probe = {}
    for asset, svc in POOLS_SERVICE.items():
        r = call(svc, CFG_SEL + asset_word(TOKENS[asset]), pin)
        if r == REVERT or not r or r == "0x":
            am_probe["config:" + asset] = "REVERT"
            continue
        w = [r[2:][i:i + 64] for i in range(0, len(r) - 2, 64)]
        am = "0x" + w[5][24:]
        am_probe["config:" + asset] = am
        if am not in spenders:
            spenders[am] = "AM-" + asset + "(from poolsService config)"
    for a in ADDRS:
        for sel, sname in (("0x5019005a", "ammAssetManagement()"),
                          ("0xd6e32448", "getAssetManagement()"),
                          ("0x16211564", "assetManagement()")):
            try:
                r = call(a, sel, pin)
            except Exception:
                am_probe[LABEL[a] + " " + sname] = "RPC-FAIL"
                continue
            if r == REVERT:
                am_probe[LABEL[a] + " " + sname] = "REVERT"
            if r and r not in ("0x", REVERT) and len(r) >= 66:
                sp = "0x" + r[-40:]
                am_probe[LABEL[a] + " " + sname] = sp
                if sp not in spenders:
                    spenders[sp] = "AM-reported-by-" + LABEL[a]
    print("AM probe:", json.dumps(am_probe, indent=1))
    # spenders reachable only through the wrap/swap branches (explicit pairs, recorded even at 0)
    EXTRA = [
        ("eETH", "0x35fA164735182de50811E8e2E824cFb9B6118ac2",
         "0x16d104009964e694761c0bf09d7be49b7e3c26fd", "0xCd5fE23C85820F7B72D0926FC9b05b43E359b7ee", "weETH.wrap spender"),
        ("eETH", "0x35fA164735182de50811E8e2E824cFb9B6118ac2",
         "0xcc2ff2d38666723ea56c122097f6215b90d74196", "0xCd5fE23C85820F7B72D0926FC9b05b43E359b7ee", "weETH.wrap spender"),
        ("stETH", "0xae7ab96520DE3A18E5e111B5eaAb095312D7fE84",
         "0x16d104009964e694761c0bf09d7be49b7e3c26fd", "0xDC24316b9AE028F1497c275EB9192a3Ea0f67022", "Curve stETH/ETH pool"),
        ("stETH", "0xae7ab96520DE3A18E5e111B5eaAb095312D7fE84",
         "0x16d104009964e694761c0bf09d7be49b7e3c26fd", "0x7f39C581F595B53c5cb19bD0b3f8dA6c935E2Ca0", "wstETH"),
        ("WETH", "0xC02aaA39b223FE8D0A0e5C4F27eAD9083C756Cc2",
         "0x16d104009964e694761c0bf09d7be49b7e3c26fd", "0xDC24316b9AE028F1497c275EB9192a3Ea0f67022", "Curve stETH/ETH pool"),
    ]
    extra_rows = []
    for tname, tok, own, sp, lbl in EXTRA:
        for o, name in ((own, own),):
            bal = u(call(tok, "0x70a08231" + o[2:].rjust(64, "0"), pin))
            al = u(call(tok, "0xdd62ed3e" + o[2:].rjust(64, "0") + sp[2:].rjust(64, "0"), pin))
            extra_rows.append({"token": tname, "token_addr": tok, "owner": o,
                               "owner_label": LABEL.get(o, o), "spender": sp,
                               "spender_label": lbl, "balance": bal, "allowance": al})
    rows = []
    for name, tok in TOKENS.items():
        for o in ADDRS:
            bal = u(call(tok, "0x70a08231" + o[2:].rjust(64, "0"), pin))
            if bal == 0:
                continue
            for sp, lbl in spenders.items():
                al = u(call(tok, "0xdd62ed3e" + o[2:].rjust(64, "0") + sp[2:].rjust(64, "0"), pin))
                if al:
                    rows.append({"token": name, "token_addr": tok, "owner": o,
                                 "owner_label": LABEL[o], "spender": sp, "spender_label": lbl,
                                 "balance": bal, "allowance": al,
                                 "infinite": al >= (1 << 255)})
    out = {"pin": pin, "rpc": RPC, "token_set": TOKENS, "spender_set": spenders,
           "am_probe": am_probe, "rows": rows, "extra_pairs": extra_rows}
    json.dump(out, open(out_path, "w"), indent=1)
    for r in rows:
        print("%-8s %-22s -> %-44s %-30s allowance=%d%s  balance=%d" % (
            r["token"], r["owner_label"], r["spender"], r["spender_label"], r["allowance"],
            " (MAX)" if r["infinite"] else "", r["balance"]))
    print("non-zero allowances:", len(rows))
    for r in extra_rows:
        print("EXTRA %-6s %-10s -> %-14s allowance=%d%s balance=%d" % (
            r["token"], r["owner"], r["spender_label"], r["allowance"],
            " (MAX)" if r["allowance"] >= (1 << 255) else "", r["balance"]))


def scan(start, end, out_path, batch=20, step=10000):
    """Approval-topic scan over the whole scope with FULL logs (the S59 census kept only t0/tx)."""
    done = set()
    try:
        for line in open(out_path):
            w = json.loads(line)
            if w.get("ok"):
                done.add(w["from"])
    except FileNotFoundError:
        pass
    todo = [b for b in range(start - start % step, end + 1, step) if b not in done]
    fh = open(out_path, "a")
    for i in range(0, len(todo), batch):
        chunk = todo[i:i + batch]
        payload = [{"jsonrpc": "2.0", "id": b, "method": "eth_getLogs",
                    "params": [{"fromBlock": hex(b), "toBlock": hex(min(b + step - 1, end)),
                                "address": ADDRS, "topics": [APPROVAL]}]} for b in chunk]
        try:
            req = urllib.request.Request(RPC, json.dumps(payload).encode(),
                                         {"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=180) as r:
                res = json.loads(r.read())
            by_id = {d["id"]: d for d in (res if isinstance(res, list) else [res])}
            for b in chunk:
                d = by_id.get(b, {})
                ok = "result" in d
                fh.write(json.dumps({"from": b, "to": min(b + step - 1, end), "ok": ok,
                                     "n": len(d["result"]) if ok else 0,
                                     "err": None if ok else d.get("error"),
                                     "logs": d.get("result", [])}) + "\n")
            fh.flush()
        except Exception as e:
            fh.write(json.dumps({"from": chunk[0], "to": chunk[-1], "ok": False, "err": str(e)}) + "\n")
            fh.flush()
        print("scanned %d/%d" % (i + len(chunk), len(todo)), flush=True)


def allowance_of(token, owner, spender, block):
    data = "0xdd62ed3e" + owner[2:].rjust(64, "0") + spender[2:].rjust(64, "0")
    res = rpc("eth_call", [{"to": token, "data": data}, hex(block)])
    return int(res, 16) if res and res != "0x" else None


def live(offline_path, pin, out_path):
    off = json.load(open(offline_path))
    rows = []
    triples = {(t["token"], t["owner"], t["spender"]) for t in off["in_scope_owner_triples"]}
    for sp in off["user_approval_spenders"]:
        for tok in off["per_token"]:
            triples.add((tok, None, sp))
    for tok, owner, sp in sorted(triples, key=lambda x: (x[0], str(x[1]), x[2])):
        code = rpc("eth_getCode", [sp, hex(pin)])
        row = {"token": tok, "token_label": LABEL.get(tok, tok),
               "owner": owner, "owner_label": LABEL.get(owner, owner) if owner else None,
               "spender": sp, "spender_label": LABEL.get(sp, None),
               "spender_is_contract": bool(code and code != "0x"),
               "spender_code_bytes": (len(code) - 2) // 2 if code and code != "0x" else 0}
        if owner:
            row["allowance_now"] = allowance_of(tok, owner, sp, pin)
        rows.append(row)
    json.dump({"pin": pin, "rpc": RPC, "rows": rows}, open(out_path, "w"), indent=1)
    for r in rows:
        print(r["token_label"], r["owner_label"], "->", r["spender"],
              "contract" if r["spender_is_contract"] else "EOA",
              r.get("allowance_now"))


if __name__ == "__main__":
    if sys.argv[1] == "scan":
        scan(int(sys.argv[2]), int(sys.argv[3]), sys.argv[4])
    elif sys.argv[1] == "offline":
        offline(sys.argv[2], sys.argv[3])
    elif sys.argv[1] == "matrix":
        matrix(int(sys.argv[2]), sys.argv[3])
    elif sys.argv[1] == "live":
        live(sys.argv[2], int(sys.argv[3]), sys.argv[4])
    else:
        print(__doc__)
