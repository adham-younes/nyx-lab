#!/usr/bin/env python3
"""s136 / Class C-136 - every `unchecked` block in the executed code, and whether any of
its arithmetic can underflow/overflow into a value that reaches a transfer or accounting write.

S162/M-588 declared `unchecked` blocks OUT OF CLASS ("a different failure mode") and did not
cover them: 6 blocks in the legacy codebase (AmmStorage:236,477 / PauseManager:36,56 /
IporMath:24,41). This harness closes that gap for all 13 deployed implementations.

Class C-136 (named before measuring): a 0.8.x `unchecked { }` block removes the compiler's
underflow/overflow check for every operation inside it. Four disjoint routes out of the property:
  (i)   LOOP_COUNTER  - the block only bumps a loop index bounded by an array length. Inert.
  (ii)  UNDERFLOW     - `a - b` with no guard `require(a >= b)` / `if (...)` in the same
                        function BEFORE the block; a wrap yields ~2^256.
  (iii) OVERFLOW      - `a + b` / `a * b`; a wrap yields a small or sign-flipped value.
  (iv)  CAST_IN_BLOCK - a `uintN(...)` / `intN(...)` / `bytesN(...)` conversion inside the block.
Each route is marked GUARDED (an explicit comparison precedes it in the same function) or
UNGUARDED. Only an UNGUARDED site whose result reaches a store/transfer/rate is a candidate.

IPOR-authored blocks are printed in full and counted separately from vendored blocks
(OpenZeppelin ERC20/SafeERC20, ABDKMathQuad) so the two are never summed. Contracts sharing a
`matchId` are analysed once; the rest are printed as aliases - counting them twice would
inflate every total (rule 169: quote the de-duplicated sample).

Read-only by construction: Sourcify v2 metadata only (no RPC, no transaction, no fork).

    python3 findings/harness/unchecked-block-census.py [--cache DIR]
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

VENDOR_MARKERS = ("node_modules/", "/lib/openzeppelin", "abdk-libraries", "openzeppelin-contracts")

FUNC = re.compile(r"^\s*function\s+(\w+)\s*\(")
DECL = re.compile(r"^\s*(?:abstract\s+contract|contract|library|interface)\s+(\w+)")
# inlined third-party code inside a flattened file: named, never summed with IPOR's own blocks
THIRD_PARTY = ("ABDKMath", "SafeERC20", "SafeCast", "ERC20", "Address", "StorageSlot",
               "Context", "Initializable", "Ownable", "UUPS", "ERC1967", "Proxiable")
LOOP_STMT = re.compile(r"^\s*(\+\+[A-Za-z_]\w*|[A-Za-z_]\w*(\+\+|--)|--[A-Za-z_]\w*)\s*;\s*$")
CAST_IN = re.compile(
    r"\b(u?int(8|16|24|32|40|48|56|64|96|128|160|192|224|248)|bytes(4|8|16|32)|u?int256)\s*\(")
SUB = re.compile(r"[\w\)\]]\s-\s[\w\(]")
ADD = re.compile(r"[\w\)\]]\s\+\s[\w\(]")
MUL = re.compile(r"[\w\)\]]\s\*\s*[\w\(]")
GUARD = re.compile(r"\b(require|assert)\s*\(|if\s*\(")


def sourcify(addr, cache):
    path = os.path.join(cache, f"{addr}.json")
    if os.path.exists(path):
        with open(path) as f:
            return json.load(f)
    url = f"https://sourcify.dev/server/v2/contract/1/{addr}?fields=abi,compilation,sources"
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
            tail = []
            for j in range(k, min(k + 8, len(lines))):
                tail.append(lines[j].strip())
                if "{" in lines[j] or ";" in lines[j]:
                    break
            return k, m.group(1), " ".join(tail)
    return 0, "<file-scope>", ""


def enclosing_decl(lines, idx):
    for k in range(idx, -1, -1):
        m = DECL.match(lines[k])
        if m:
            return m.group(1)
    return "<file-scope>"


def block_body(lines, open_idx):
    depth = 0
    out = []
    for k in range(open_idx, len(lines)):
        for ch in lines[k]:
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
        if k > open_idx:
            s = lines[k].strip()
            if s and s not in ("}", "};"):
                out.append(s)
        if depth <= 0 and k > open_idx:
            break
    return out


def guards_before(lines, func_start, open_idx):
    return [l.strip() for l in lines[func_start:open_idx]
            if GUARD.search(l) and not l.strip().startswith("//")]


def classify(body):
    stmts = [s for s in body if not s.startswith("//")]
    if stmts and all(LOOP_STMT.match(s) for s in stmts):
        return "LOOP_COUNTER", []
    hits = []
    for s in stmts:
        if SUB.search(s):
            hits.append(("UNDERFLOW", s))
        if ADD.search(s) or MUL.search(s):
            hits.append(("OVERFLOW", s))
        if CAST_IN.search(s):
            hits.append(("CAST_IN_BLOCK", s))
    return ("|".join(sorted({h[0] for h in hits})) if hits else "UNCLASSIFIED"), hits


def analyse(sources):
    rows = []
    for path, body in sorted(sources.items()):
        content = body.get("content", "") if isinstance(body, dict) else str(body)
        lines = content.splitlines()
        for i, line in enumerate(lines):
            if "unchecked" not in line.split("//")[0]:
                continue
            fs, fn, sig = enclosing_function(lines, i)
            body = block_body(lines, i)
            route, hits = classify(body)
            decl = enclosing_decl(lines, i)
            inside = []
            for s in body:
                if GUARD.search(s):
                    inside.append(s)
                elif hits and any(h[1] == s for h in hits):
                    break
            rows.append({
                "path": path, "line": i + 1, "fn": fn, "sig": sig, "route": route,
                "hits": hits, "guards": guards_before(lines, fs, i),
                "inner_guards": inside,
                "body": body, "decl": decl,
                "vendor": any(v in path for v in VENDOR_MARKERS),
                "third_party": any(t in decl for t in THIRD_PARTY),
            })
    return rows


def main():
    cache = "findings/snapshots/.sourcify-cache"
    argv = sys.argv[1:]
    if argv[:1] == ["--cache"] and len(argv) > 1:
        cache = argv[1]

    by_match, aliases = {}, []
    for label, addr in SCOPE:
        try:
            j = sourcify(addr.lower(), cache)
        except Exception as e:  # noqa: BLE001
            print(f"\n=== {label} {addr}\n  FETCH_FAILED {e!r} -> UNMEASURED")
            continue
        key = j.get("matchId") or addr
        if key in by_match:
            aliases.append((label, key, by_match[key][0]))
        else:
            by_match[key] = (label, j.get("runtimeMatch"), key, j.get("sources") or {})

    totals = {"ipor": {}, "vendor": {}}
    unguarded = []
    per_decl = {}
    for key, (label, rm, _k, sources) in by_match.items():
        rows = analyse(sources)
        ipor = [r for r in rows if not (r["vendor"] or r["third_party"])]
        vend = [r for r in rows if r["vendor"] or r["third_party"]]
        print(f"\n=== {label}   runtimeMatch={rm}  matchId={key}  files={len(sources)}  "
              f"ipor_blocks={len(ipor)} third_party_blocks={len(vend)}")
        for r in ipor:
            per_decl.setdefault(r["decl"], []).append(r)
            print(f"  {r['path']}")
            print(f"    L{r['line']:<5} {r['route']:<14} {r['fn']:<42} {r['sig'][:64]}")
            for k, s in r["hits"]:
                print(f"       {k:<13} {s[:110]}")
            for g in r["guards"][:4]:
                print(f"       guard?      {g[:110]}")
            if r["route"] != "LOOP_COUNTER":
                for s in r["body"]:
                    print(f"       | {s[:110]}")
            for k in r["route"].split("|"):
                totals["ipor"][k] = totals["ipor"].get(k, 0) + 1
            if (r["route"] not in ("LOOP_COUNTER", "UNCLASSIFIED")
                    and not r["guards"] and not r["inner_guards"]):
                unguarded.append(("IPOR " + label, r["path"], r["line"], r["fn"],
                                  r["route"], [h[1] for h in r["hits"]]))
        for r in vend:
            for k in r["route"].split("|"):
                totals["vendor"][k] = totals["vendor"].get(k, 0) + 1
            if (r["route"] not in ("LOOP_COUNTER", "UNCLASSIFIED")
                    and not r["guards"] and not r["inner_guards"]):
                unguarded.append(("VENDORED " + label, r["path"].split("/")[-1], r["line"],
                                  r["fn"], r["route"], [h[1] for h in r["hits"]]))
        if vend:
            print(f"  vendored blocks: {len(vend)} in "
                  f"{sorted({r['path'].split('/')[-1] for r in vend})}")

    if aliases:
        print("\nALIASES (same matchId as an analysed contract, not re-counted):")
        for label, key, first in aliases:
            print(f"  {label}  ==  {first}  ({key})")

    print("\n" + "=" * 78)
    print("PER-DECLARATION (IPOR-authored declarations only)")
    for decl, rows in sorted(per_decl.items()):
        cnt = {}
        for r in rows:
            for k in r["route"].split("|"):
                cnt[k] = cnt.get(k, 0) + 1
        bare = [r for r in rows if r["route"] not in ("LOOP_COUNTER", "UNCLASSIFIED")
                and not r["guards"] and not r["inner_guards"]]
        print(f"  {decl:<30} blocks={len(rows):<3} " +
              " ".join(f"{k}={v}" for k, v in sorted(cnt.items())) +
              f"  NO_GUARD={len(bare)}")
    print("\n" + "=" * 78)
    print(f"C-136 CENSUS over {len(by_match)} deployed implementations")
    print("  IPOR-authored  " + "  ".join(f"{k}={v}" for k, v in sorted(totals["ipor"].items())))
    print("  vendored       " + "  ".join(f"{k}={v}" for k, v in sorted(totals["vendor"].items())))
    print(f"  UNGUARDED arithmetic sites = {len(unguarded)}")
    for label, path, ln, fn, route, exprs in unguarded:
        print(f"    {label} :: {path} L{ln} {fn} [{route}] {exprs[0][:100]}")
    print("  routes counted per block; a block may carry more than one route")


if __name__ == "__main__":
    main()
