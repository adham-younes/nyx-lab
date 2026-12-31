#!/usr/bin/env python3
"""Which in-scope functions have never been written about? ABI census x findings corpus.

Read-only: Sourcify v2 metadata only (no RPC, no transaction). The ABI is the same
ground truth S106/M-383 used to prove the deployed dispatch surface == the verified ABI,
so the ABI function list IS the reachable entry-point list.

    python3 findings/harness/coverage-matrix.py [--cache DIR]

For every in-scope contract it computes the canonical 4-byte selectors, then greps the
written corpus (findings/*.md, findings/**/*.md, findings/harness/*.py, state/engage/*.md)
for each function NAME and each selector hex, and prints the functions with zero hits.

This is a MENTION heuristic, not a proof of analysis: a hit means the name appears
somewhere in the written record, not that the behaviour was measured. Its only strong
output is the NEGATIVE side - a function nobody has ever named is certainly unreviewed,
and that list is what names a new class.
"""
import glob
import json
import os
import sys
import urllib.request

UA = {"user-agent": "nyx/1.0 (+read-only)"}

SCOPE = [
    ("impl IporProtocolRouterEthereum", "0xcc735caf5354415308dbd826e9734a70b69461d6"),
    ("impl AmmTreasuryBaseV2 stETH", "0x30ae182cc30d312dd4f2824c635b8dc5f805153c"),
    ("impl AmmTreasuryBaseV2 weETH", "0xb1c0ccb170f0af6ec8ad6a8622d0136fb744f0c0"),
    ("impl AmmTreasury legacy USDC", "0x866d6c951c4b29120e5a545440280ad8d4a0eb49"),
    ("impl AmmTreasury legacy USDT", "0xabcb3ad4f5ec4f662c4e253916d952244049a82b"),
    ("impl AmmStorage legacy USDC", "0x91c35e8edc103468692d2394b48b0b3d228f6ab1"),
    ("impl AmmStorage legacy USDT", "0x622827f76a106aa9f4399d8e2f5ff9822a593f2e"),
    ("impl AmmStorageBaseV1 weETH", "0x4f4f1613e9bb13e874d1d066dfeb2aacfe84ef8c"),
    ("impl AmmStorageBaseV1 stETH", "0x95257efe3ab9d36969d0014553eafcdca594a281"),
    ("ipUSDC", "0x7c0e72f431FD69560D951e4C04A4de3657621a88"),
    ("ipUSDT", "0x9Bd2177027edEE300DC9F1fb88F24DB6e5e1edC6"),
    ("ipweETH", "0xaC5B04988BC71bEE96f8D93040777Db3ef166125"),
    ("ipstETH", "0xc40431b6C510AeB45Fbb5e21E40D49F12b0c1F0c"),
]

CORPUS_GLOBS = [
    "findings/*.md",
    "findings/**/*.md",
    "findings/harness/*.py",
    "state/engage/*.md",
]


def keccak(b):
    from Crypto.Hash import keccak as _k

    h = _k.new(digest_bits=256)
    h.update(b)
    return h.digest()


def canonical(t):
    if t.get("type", "").startswith("tuple"):
        return "(" + ",".join(canonical(c) for c in t.get("components", [])) + ")" + t["type"][len("tuple"):]
    return t["type"]


def sourcify(addr, cache):
    path = os.path.join(cache, f"{addr}.json")
    if os.path.exists(path):
        with open(path) as f:
            return json.load(f)
    url = f"https://sourcify.dev/server/v2/contract/1/{addr}?fields=abi,compilation"
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=90) as r:
        j = json.loads(r.read())
    os.makedirs(cache, exist_ok=True)
    with open(path, "w") as f:
        json.dump(j, f)
    return j


def load_corpus():
    blobs = {}
    for pat in CORPUS_GLOBS:
        for p in glob.glob(pat, recursive=True):
            try:
                with open(p, errors="ignore") as f:
                    blobs[p] = f.read()
            except OSError:
                pass
    return blobs


def main():
    cache = "findings/snapshots/s100-20261231T0341Z/sourcify-cache"
    if "--cache" in sys.argv:
        cache = sys.argv[sys.argv.index("--cache") + 1]
    corpus = load_corpus()
    joined = "\n".join(corpus.values())
    print(f"# coverage-matrix | corpus files={len(corpus)} bytes={len(joined)} | source=sourcify v2 abi")

    total = total_view = 0
    never = {}
    for name, addr in SCOPE:
        try:
            j = sourcify(addr, cache)
        except Exception as e:  # noqa: BLE001
            print(f"{name} {addr}: SOURCIFY_ERROR {e}")
            continue
        abi = j.get("abi")
        if not isinstance(abi, list):
            print(f"{name} {addr}: NO_ABI {str(abi)[:120]}")
            continue
        fns = []
        for e in abi:
            if e.get("type") != "function":
                continue
            sig = e["name"] + "(" + ",".join(canonical(i) for i in e.get("inputs", [])) + ")"
            sel = keccak(sig.encode())[:4].hex()
            const = e.get("stateMutability") in ("view", "pure")
            fns.append((sig, sel, const))
        unseen = []
        for sig, sel, const in fns:
            fname = sig.split("(")[0]
            hits = joined.count(fname) + joined.count(sel)
            total += 1
            total_view += const
            if hits == 0:
                unseen.append((sig, sel, const))
        never[name] = unseen
        print(f"\n{name} {addr}: abi_fns={len(fns)} never_named={len(unseen)}")
        for sig, sel, const in unseen:
            print(f"   {'view ' if const else 'WRITE'} 0x{sel}  {sig}")

    print("\n# SUMMARY")
    print(f"abi_functions={total} view_or_pure={total_view} state_changing={total - total_view}")
    n_unseen = sum(len(v) for v in never.values())
    n_unseen_w = sum(1 for v in never.values() for f in v if not f[2])
    print(f"never_named={n_unseen} of which_state_changing={n_unseen_w}")
    for name, unseen in never.items():
        w = [s for s, _, c in unseen if not c]
        if w:
            print(f"WRITE_UNREVIEWED {name}: {', '.join(w)}")


if __name__ == "__main__":
    main()
