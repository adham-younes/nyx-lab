#!/usr/bin/env python3
"""Narrowing-cast family census over the 12 in-scope contracts' VERIFIED source.

Class C-135 (named before measuring): every integer-narrowing conversion site in the
executed code (`.toUintN()` / `uintN(x)` / `intN(x)`), classified by whether the
converted value can be attacker-influenced and whether a bound precedes the cast.
A silent truncation on a user-supplied amount is a loss-of-funds shape; a truncation
on an internal accounting word is not.

Read-only by construction: Sourcify v2 metadata only (no RPC, no transaction, no fork).
`runtimeMatch` is printed per contract so the provenance of the source is stated: only
`exact_match` licenses "this is the code that runs".

    python3 findings/harness/narrowing-cast-census.py [--cache DIR]
"""
import json
import os
import re
import sys
import urllib.request

UA = {"user-agent": "nyx/1.0 (+read-only)"}

SCOPE = [
    ("IporProtocolRouterEthereum 0xcc73..61d6", "0xcc735caf5354415308dbd826e9734a70b69461d6"),
    ("AmmTreasuryBaseV2 stETH 0x30ae..153c", "0x30ae182cc30d312dd4f2824c635b8dc5f805153c"),
    ("AmmTreasuryBaseV2 weETH 0xb1c0..f0c0", "0xb1c0ccb170f0af6ec8ad6a8622d0136fb744f0c0"),
    ("AmmTreasury legacy USDC 0x866d..eb49", "0x866d6c951c4b29120e5a545440280ad8d4a0eb49"),
    ("AmmTreasury legacy USDT 0xabcb..a82b", "0xabcb3ad4f5ec4f662c4e253916d952244049a82b"),
    ("AmmStorage legacy USDC 0x91c3..6ab1", "0x91c35e8edc103468692d2394b48b0b3d228f6ab1"),
    ("AmmStorage legacy USDT 0x6228..3f2e", "0x622827f76a106aa9f4399d8e2f5ff9822a593f2e"),
    ("AmmStorageBaseV1 weETH 0x4f4f..ef8c", "0x4f4f1613e9bb13e874d1d066dfeb2aacfe84ef8c"),
    ("AmmStorageBaseV1 stETH 0x9525..a281", "0x95257efe3ab9d36969d0014553eafcdca594a281"),
    ("ipUSDC", "0x7c0e72f431FD69560D951e4C04A4de3657621a88"),
    ("ipUSDT", "0x9Bd2177027edEE300DC9F1fb88F24DB6e5e1edC6"),
    ("ipweETH", "0xaC5B04988BC71bEE96f8D93040777Db3ef166125"),
    ("ipstETH", "0xc40431b6C510AeB45Fbb5e21E40D49F12b0c1F0c"),
]

# a narrowing conversion is any cast to a type strictly narrower than 256 bits
CAST = re.compile(r"(?:\.to)?(?:u?int)(8|16|24|32|40|48|56|64|72|80|88|96|104|112|120|128|136|144|152|160|168|176|184|192|200|208|216|224|232|240|248)\s*\(")
FUNC = re.compile(r"^\s*function\s+(\w+)\s*\(")
SIGH = re.compile(r"^\s*(function|modifier|constructor)\b")


def sourcify(addr, cache):
    path = os.path.join(cache, f"{addr}.json")
    if os.path.exists(path):
        with open(path) as f:
            return json.load(f)
    url = (
        f"https://sourcify.dev/server/v2/contract/1/{addr}"
        "?fields=abi,compilation,sources"
    )
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=180) as r:
        j = json.loads(r.read())
    os.makedirs(cache, exist_ok=True)
    with open(path, "w") as f:
        json.dump(j, f)
    return j


def enclosing_function(lines, idx):
    for k in range(idx, -1, -1):
        m = FUNC.match(lines[k])
        if m:
            # walk forward to the '{' to read the visibility/mutability tail
            tail = []
            for j in range(k, min(k + 8, len(lines))):
                tail.append(lines[j].strip())
                if "{" in lines[j] or ";" in lines[j]:
                    break
            return m.group(1), " ".join(tail)
    return "<file-scope>", ""


def main():
    cache = "findings/snapshots/.sourcify-cache"
    if args := [a for a in sys.argv[1:]]:
        if args[0] == "--cache" and len(args) > 1:
            cache = args[1]

    grand = 0
    for label, addr in SCOPE:
        try:
            j = sourcify(addr.lower(), cache)
        except Exception as e:  # noqa: BLE001 - a failed fetch is UNMEASURED, never 0
            print(f"\n=== {label} {addr}\n  FETCH_FAILED {e!r} -> UNMEASURED")
            grand += 0
            continue
        rm = j.get("runtimeMatch")
        sources = j.get("sources") or {}
        print(f"\n=== {label} {addr}")
        print(f"  runtimeMatch={rm} matchId={j.get('matchId')} files={len(sources)}")
        hits = 0
        per_file = {}
        for path, body in sorted(sources.items()):
            content = body.get("content", "") if isinstance(body, dict) else str(body)
            lines = content.splitlines()
            for i, line in enumerate(lines):
                s = line.strip()
                if s.startswith("//") or s.startswith("*"):
                    continue
                for m in CAST.finditer(line):
                    width = int(m.group(1))
                    if width >= 256:
                        continue
                    fn, sig = enclosing_function(lines, i)
                    is_entry = bool(re.search(r"\b(external|public)\b", sig)) and not re.search(
                        r"\b(view|pure)\b", sig
                    )
                    per_file.setdefault(path, []).append((i + 1, fn, is_entry, s[:150], width))
                    hits += 1
        for path, rows in sorted(per_file.items()):
            print(f"  -- {path}  sites={len(rows)}")
            for line_no, fn, is_entry, text, width in rows:
                tag = "ENTRY" if is_entry else "inner"
                print(f"     L{line_no:<5} u{width:<3} {tag:<5} {fn:<38} {text}")
        print(f"  NARROW_SITES {label.split()[0]} = {hits}")
        grand += hits

    print(f"\n# SUMMARY narrowing_sites_total={grand} contracts={len(SCOPE)}")


if __name__ == "__main__":
    main()
