#!/usr/bin/env python3
"""Attribution census: who sent every privileged event ever emitted in the IPOR scope?

Reads the full-life census JSONL (scope-full-life-event-census.py census), keeps the
privileged event classes, resolves each transaction with eth_getTransactionReceipt
(batched: gives the sender AND the log payloads), decodes Upgraded(address), and
compares the final logged implementation of every proxy with the EIP-1967 implementation
slot read at head.

Read-only: eth_getTransactionReceipt / eth_getStorageAt / eth_blockNumber only.
"""
import json, sys, time, urllib.request
from importlib.machinery import SourceFileLoader

H = SourceFileLoader("census", __file__.rsplit("/", 1)[0] + "/scope-full-life-event-census.py").load_module()
RPC = H.RPC
IMPL_SLOT = "0x360894a13ba1a3210667c828492db98dca3e2076cc3735a920a3ca505d382bbc"

SIGS = ["Upgraded(address)", "OwnershipTransferred(address,address)",
        "AppointedToTransferOwnership(address)", "Paused(address)", "Unpaused(address)",
        "PauseGuardiansAdded(address[])", "PauseGuardiansRemoved(address[])",
        "AmmPoolsParamsChanged(address,uint32,uint32,uint16)",
        "AmmSwapsLiquidatorChanged(address,address,bool)",
        "AmmAppointedToRebalanceChanged(address,address,bool)",
        "MiltonChanged(address,address,address)", "MiltonSpreadModelChanged(address,address,address)",
        "JosephChanged(address,address,address)", "TokenManagerChanged(address)",
        "AutoUpdateIporIndexThresholdChanged(address,uint256,uint256)", "Initialized(uint8)"]
PRIV = {H.sig_hash(s): s.split("(")[0] for s in SIGS}
UP = H.sig_hash("Upgraded(address)")


def batch(payload, tries=5, timeout=120):
    body = json.dumps(payload).encode()
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(RPC, data=body,
                                         headers={"content-type": "application/json",
                                                  "User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=timeout) as f:
                res = json.load(f)
            if isinstance(res, list):
                return {x["id"]: x for x in res}
            last = str(res)[:120]
        except Exception as e:
            last = f"{type(e).__name__}: {e}"
        time.sleep(2 * (i + 1))
    raise RuntimeError(last)


def main(census_path, topics_path):
    topics = json.load(open(topics_path))
    for t, name in PRIV.items():
        got = topics.get(t, {}).get("sig", "")
        assert got.startswith(name + "("), f"topic mismatch for {name}: {t} -> {got}"

    rows = []
    for line in open(census_path):
        r = json.loads(line)
        if not r.get("ok"):
            continue
        for lg in r["logs"]:
            if lg["t0"] in PRIV:
                rows.append(lg)
    txs = sorted({r["tx"] for r in rows})
    print(f"privileged logs={len(rows)} unique_txs={len(txs)}", flush=True)

    recv = {}
    for i in range(0, len(txs), 20):
        chunk = txs[i:i + 20]
        res = batch([{"jsonrpc": "2.0", "id": j, "method": "eth_getTransactionReceipt",
                      "params": [t]} for j, t in enumerate(chunk)])
        for j, t in enumerate(chunk):
            r = res.get(j, {})
            if "result" in r and r["result"]:
                recv[t] = r["result"]
            else:
                print(f"  receipt missing {t}: {str(r.get('error'))[:80]}", flush=True)
        time.sleep(0.3)

    agg, impl_hist = {}, {}
    for r in rows:
        rc = recv.get(r["tx"], {})
        s = rc.get("from", "?").lower()
        k = (PRIV[r["t0"]], H.LABEL.get(r["a"], r["a"]), s)
        e = agg.setdefault(k, {"n": 0, "first": r["blk"], "last": r["blk"]})
        e["n"] += 1
        e["first"] = min(e["first"], r["blk"])
        e["last"] = max(e["last"], r["blk"])
        if r["t0"] == UP:
            for lg in rc.get("logs", []):
                if lg["address"].lower() == r["a"] and lg["topics"][0] == UP:
                    # OZ ERC1967Upgrade: event Upgraded(address indexed implementation)
                    impl = "0x" + lg["topics"][1][-40:] if len(lg["topics"]) > 1 else "0x" + lg["data"][-40:]
                    impl_hist.setdefault(r["a"], []).append((r["blk"], impl, s, r["tx"]))

    print(f"\n{'event':38s} {'proxy':28s} {'sender':44s} {'n':>4s} {'first':>10s} {'last':>10s}")
    for k in sorted(agg):
        e = agg[k]
        print(f"{k[0]:38s} {k[1]:28s} {k[2]:44s} {e['n']:4d} {e['first']:10d} {e['last']:10d}")

    txs_to = {}
    for i in range(0, len(txs), 20):
        chunk = txs[i:i + 20]
        res = batch([{"jsonrpc": "2.0", "id": j, "method": "eth_getTransactionByHash",
                      "params": [t]} for j, t in enumerate(chunk)])
        for j, t in enumerate(chunk):
            r = res.get(j, {})
            if r.get("result"):
                txs_to[t] = (r["result"]["from"].lower(), (r["result"].get("to") or "").lower())
        time.sleep(0.3)
    print("\n(sender -> tx.to) pairs, with tx counts:")
    pairs = {}
    for t, (frm, to) in txs_to.items():
        pairs[(frm, to)] = pairs.get((frm, to), 0) + 1
    for (frm, to), n in sorted(pairs.items(), key=lambda kv: -kv[1]):
        print(f"  {frm} -> {to or '(create)'}  txs={n}")

    print("\ndistinct senders:")
    senders = {}
    for rc in recv.values():
        s = rc.get("from", "?").lower()
        senders[s] = senders.get(s, 0) + 1
    for s, n in sorted(senders.items(), key=lambda kv: -kv[1]):
        print(f"  {s}  txs={n}")

    head = int(H.post({"jsonrpc": "2.0", "id": 1, "method": "eth_blockNumber", "params": []})["result"], 16)
    print(f"\nUpgraded(newImpl) lineage vs EIP-1967 slot at head={head}:")
    for a, hist in sorted(impl_hist.items()):
        hist.sort()
        slot = H.post({"jsonrpc": "2.0", "id": 1, "method": "eth_getStorageAt",
                       "params": [a, IMPL_SLOT, hex(head)]})["result"]
        cur = "0x" + slot[-40:]
        print(f"\n  {H.LABEL.get(a, a)} {a}  slot={cur}")
        for blk, impl, s, tx in hist:
            print(f"    {blk:10d} -> {impl} by {s}  tx={tx}  {'== slot' if impl == cur else ''}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
