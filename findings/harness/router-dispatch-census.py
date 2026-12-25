#!/usr/bin/env python3
"""Mechanical census of IporProtocolRouterEthereum._getRouterImplementation.

Input : directory of Sourcify sources (contracts/**), i.e. /tmp/s2p/src
Output: TSV  signature \t selector \t guard \t target
guard: owner | nonreentrant | nonreentrant+owner | none(view)
Read-only: no chain access.
"""
import os
import re
import subprocess
import sys

ROOT = sys.argv[1] if len(sys.argv) > 1 else "/tmp/s2p/src"
ROUTER = os.path.join(ROOT, "contracts/chains/ethereum/router/IporProtocolRouterEthereum.sol")


def strip_comments(s):
    s = re.sub(r"/\*.*?\*/", "", s, flags=re.S)
    s = re.sub(r"//[^\n]*", "", s)
    return s


def interfaces(root):
    """name -> (contract, [(fname, signature)]) from every interface file."""
    out = {}
    for dirpath, _, files in os.walk(root):
        for f in files:
            if not f.endswith(".sol"):
                continue
            p = os.path.join(dirpath, f)
            src = strip_comments(open(p).read())
            for m in re.finditer(r"\binterface\s+(\w+)", src):
                cname = m.group(1)
                body = src[m.end():]
                fns = {}
                for fm in re.finditer(r"function\s+(\w+)\s*\(", body):
                    # balanced-paren param list
                    i = fm.end() - 1
                    depth = 0
                    for j in range(i, len(body)):
                        if body[j] == "(":
                            depth += 1
                        elif body[j] == ")":
                            depth -= 1
                            if depth == 0:
                                params = body[i + 1:j]
                                break
                    else:
                        continue
                    types = []
                    for prm in split_params(params):
                        prm = prm.strip()
                        if not prm:
                            continue
                        t = prm.split()[0]
                        types.append(t)
                    fns[fm.group(1)] = "%s(%s)" % (fm.group(1), ",".join(types))
                out[cname] = fns
    return out


def split_params(p):
    parts, depth, cur = [], 0, ""
    for ch in p:
        if ch in "([":
            depth += 1
        elif ch in ")]":
            depth -= 1
        if ch == "," and depth == 0:
            parts.append(cur)
            cur = ""
        else:
            cur += ch
    parts.append(cur)
    return parts


def selector(sig):
    try:
        return subprocess.run(["cast", "sig", sig], capture_output=True, text=True, check=True).stdout.strip()
    except Exception:
        return "?"


def main():
    src = strip_comments(open(ROUTER).read())
    body = src[src.index("function _getRouterImplementation"):]
    ifns = interfaces(ROOT)

    # branches are delimited by "} else if (" at the dispatch's top level; inner `if (batchOperation...)`
    # must not split a branch, so only that exact top-level separator is used.
    starts = [m.start() for m in re.finditer(r"\}\s*else\s+if\s*\(", body)]
    starts.insert(0, re.search(r"\bif\s*\(", body).start())
    rows = []
    for n, s in enumerate(starts):
        e = starts[n + 1] if n + 1 < len(starts) else len(body)
        chunk = body[s:e]
        guard = []
        if "_nonReentrantBefore()" in chunk:
            guard.append("nonreentrant")
        if "_onlyOwner()" in chunk:
            guard.append("owner")
        # target: last `return X;` in the chunk (may be inside the branch)
        tm = re.findall(r"return\s+([^;]+);", chunk)
        target = tm[0].strip() if tm else "?"
        for cm in re.finditer(r"(?:sig\s*==\s*)?\w*\.?(\w+)\.selector", chunk):
            pass
        # selector refs: IFace.fn.selector, plus _checkFunctionSigAndIsNotPause(sig, IFace.fn.selector)
        refs = re.findall(r"(?:_checkFunctionSigAndIsNotPause\s*\(\s*sig\s*,\s*|sig\s*==\s*)?([IA]\w+)\.(\w+)\.selector", chunk)
        for cname, fname in refs:
            sig = ifns.get(cname, {}).get(fname, f"{fname}(?)")
            rows.append((sig, selector(sig), "+".join(guard) or "none(view)", target))

    seen = set()
    print("signature\tselector\tguard\ttarget")
    for r in rows:
        key = (r[0], r[2], r[3])
        if key in seen:
            continue
        seen.add(key)
        print("\t".join(r))
    sys.stderr.write(f"rows={len(rows)} unique={len(seen)}\n")


if __name__ == "__main__":
    main()
