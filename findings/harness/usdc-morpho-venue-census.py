#!/usr/bin/env python3
"""s124: which Morpho Blue market ids has the AM vault ever held a supply position in?

usdc-payability-identity.py decomposes payability against a HAND-WRITTEN list of market ids. That is
exactly the failure mode of rule 171 / rule 173: an id list assumed complete. This probe derives the
list from the venue's own events instead - every Morpho `Supply` and `Withdraw` whose indexed
`onBehalf` is the vault - and prints the distinct ids with their event counts.

Read-only: eth_getLogs only (mevblocker; drpc rejects log ranges). No transaction, no fork, no gate op.
usage: python3 findings/harness/usdc-morpho-venue-census.py [from] [to]
"""
import importlib.util
import json
import os
import sys
import time
import urllib.request

_here = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("nav", os.path.join(_here, "pools-am-nav-probe.py"))
nav = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(nav)

VAULT = "0x43Ee0243eA8CF02f7087d8B16C8D2007CC9c7cA2"
MORPHO = "0xbbbbbbbbbb9cc5e90e3b3af64bdaf62c37eeffcb"
LOG_RPC = os.environ.get("LOG_RPC", "https://rpc.mevblocker.io")
CHUNK = int(os.environ.get("LOG_CHUNK", "3000"))

TOPICS = {
    "0x" + nav.keccak256(b"Supply(bytes32,address,address,uint256,uint256)").hex(): "Supply",
    "0x" + nav.keccak256(b"Withdraw(bytes32,address,address,address,uint256,uint256)").hex(): "Withdraw",
}
PAD = "0x" + "00" * 12 + VAULT[2:].lower()


def logs(rpc_from, to, topic0):
    out, cur = [], rpc_from
    while cur <= to:
        hi = min(cur + CHUNK - 1, to)
        body = {"jsonrpc": "2.0", "id": 1, "method": "eth_getLogs",
                "params": [{"address": MORPHO, "fromBlock": hex(cur), "toBlock": hex(hi),
                            "topics": [topic0, None, None, PAD]}]}
        # mevblocker 403s the default urllib UA; retry 429/403 with backoff (rule 159)
        last = None
        for i in range(5):
            try:
                req = urllib.request.Request(LOG_RPC, data=json.dumps(body).encode(),
                                             headers={"content-type": "application/json",
                                                      "user-agent": "curl/8.5.0"})
                with urllib.request.urlopen(req, timeout=60) as resp:
                    r = json.loads(resp.read())
                if "error" in r:
                    raise RuntimeError(r["error"])
                out += r["result"]
                break
            except Exception as e:  # noqa: BLE001
                last = e
                time.sleep(2 + 4 * i)
        else:
            raise RuntimeError(f"{cur}-{hi}: {last}")
        cur = hi + 1
    return out


def main():
    lo = int(sys.argv[1]) if len(sys.argv) > 1 else 26_700_000
    hi = int(sys.argv[2]) if len(sys.argv) > 2 else int(nav.rpc("eth_blockNumber", []), 16) - 1
    print(f"# usdc-morpho-venue-census vault={VAULT} window=[{lo},{hi}] log_rpc={LOG_RPC} chunk={CHUNK}")
    per = {}
    # Supply data = [assets, shares]; Withdraw data = [caller, assets, shares] - the caller word is an
    # address, and reading it as `assets` inflates the total by ~1e45 (s124 rule 174).
    ASSET_WORD = {"Supply": 0, "Withdraw": 1}
    for topic0, name in TOPICS.items():
        evs = logs(lo, hi, topic0)
        print(f"{name}: {len(evs)} events with onBehalf=vault over [{lo},{hi}]")
        for lg in evs:
            mid = lg["topics"][1]
            w = [lg["data"][2:][j:j + 64] for j in range(0, len(lg["data"][2:]) - len(lg["data"][2:]) % 64, 64)]
            k = ASSET_WORD[name]
            assets = int(w[k], 16) if len(w) > k else 0
            e = per.setdefault(mid, {"Supply": [], "Withdraw": []})
            e[name].append((int(lg["blockNumber"], 16), assets))
    if os.environ.get("TIMELINE"):
        tk = {"0x3a85e619751152991742810df6ec69ce473daef99e28a64ab2340d7b7ccfee49": "A",
              "0x64d65c9a2d91c36d56fbc42d69e979335320169b3df63bf92789e2c8883fcc64": "B",
              "0xb323495f7e4148be5643a4ea4a8221eef163e4bccfdedc2a6f4696baacbc86cc": "C"}
        rows = []
        for mid, e in per.items():
            for kind in ("Supply", "Withdraw"):
                for blk, assets in e[kind]:
                    rows.append((blk, kind, tk.get(mid, mid[:10]), assets))
        print("TIMELINE (venue events, ascending):")
        for blk, kind, tag, assets in sorted(rows):
            print(f"  {blk} {tag} {kind:8s} {assets:,}")
    print(f"DISTINCT market ids: {len(per)}")
    for mid, e in sorted(per.items()):
        s, w = e["Supply"], e["Withdraw"]
        print(f"  {mid} supply={len(s)} withdraw={len(w)} "
              f"first_supply={s[0][0] if s else '-'} last_withdraw={w[-1][0] if w else '-'} "
              f"sum_supply_assets={sum(a for _, a in s):,} sum_withdraw_assets={sum(a for _, a in w):,}")


if __name__ == "__main__":
    main()
