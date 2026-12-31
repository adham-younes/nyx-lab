#!/usr/bin/env python3
"""s103 / C-103 UNCHECKED-ARITHMETIC: every `unchecked { }` block in the deployed-era sources
of the value-holding in-scope contracts, with its enclosing function and whether it touches a
value quantity.

Why this class: solidity >=0.8 is checked by default, so the only way an in-scope balance
subtraction can underflow is inside an explicit `unchecked` block (or a raw assembly
add/sub).  The corpus has reviewed guards, rounding and decimals, never this.

Read-only: local files only.  No RPC, no transaction.

usage: python3 unchecked-arithmetic-census.py [file.sol ...]
default file set = the cached Sourcify sources of AmmStorage / AmmTreasury / AmmStorageBaseV1 /
AmmTreasuryBaseV2 / AmmPoolsService / AmmPoolsServiceStEth (dedup by content).
"""
import hashlib
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SNAP = os.path.join(HERE, "..", "snapshots")
DEFAULT = [
    "20261225T0021Z/src/0x91c35e8e/lib/ipor-protocol/contracts/amm/AmmStorage.sol",
    "20261225T0021Z/src/0x622827f7/lib/ipor-protocol/contracts/amm/AmmStorage.sol",
    "20261225T0021Z/src/0x866d6c95/lib/ipor-protocol/contracts/amm/AmmTreasury.sol",
    "20261225T0021Z/src/0xabcb3ad4/lib/ipor-protocol/contracts/amm/AmmTreasury.sol",
    "20261225T0021Z/src/0x4f4f1613/AmmStorageBaseV1.sol",
    "s71-20261230T0002Z/src/AmmTreasuryBaseV2.sol",
    "20261225T0350Z/src/AmmPoolsService.sol",
    "20261225T0505Z/src/AmmPoolsServiceStEth.sol",
]

# a value quantity: balance / bucket / share / liquidity / fee / notional / amount
VALUE_ID = re.compile(
    r"\b(liquidityPool|totalLiquidity|balance|balances|shares|share|amount|fee|fees|"
    r"notional|collateral|collat\w*|supply|Supply|totalAssets|assets|wad|unwrapped|"
    r"remaining|deposited|redeemed|paid|owed)\w*")
ARITH = re.compile(r"[+\-*/]=?|\+\+|--")


def strip_noise(src):
    """Blank out // and /* */ comments and string literals, preserving byte offsets/newlines."""
    out = list(src)
    i, n = 0, len(src)
    while i < n:
        if src.startswith("//", i):
            j = src.find("\n", i)
            j = n if j < 0 else j
            for k in range(i, j):
                out[k] = " "
            i = j
        elif src.startswith("/*", i):
            j = src.find("*/", i + 2)
            j = n if j < 0 else j + 2
            for k in range(i, j):
                if out[k] != "\n":
                    out[k] = " "
            i = j
        elif src[i] in "\"'":
            q = src[i]
            j = i + 1
            while j < n and src[j] != q:
                j += 2 if src[j] == "\\" else 1
            for k in range(i, min(j + 1, n)):
                if out[k] != "\n":
                    out[k] = " "
            i = j + 1
        else:
            i += 1
    return "".join(out)


def blocks(clean):
    """Yield (start, end, body) for every `unchecked {` block, brace-matched."""
    for m in re.finditer(r"\bunchecked\s*\{", clean):
        depth, i = 0, m.end() - 1
        while i < len(clean):
            if clean[i] == "{":
                depth += 1
            elif clean[i] == "}":
                depth -= 1
                if depth == 0:
                    yield m.start(), i + 1, clean[m.end():i]
                    break
            i += 1


def enclosing_function(clean, pos):
    m = None
    for m2 in re.finditer(r"\b(function|modifier|constructor)\s+([A-Za-z0-9_]*)", clean[:pos]):
        m = m2
    return m.group(2) or "(ctor)" if m else "(file scope)"


def line_of(src, pos):
    return src.count("\n", 0, pos) + 1


def main():
    paths = sys.argv[1:] or [os.path.join(SNAP, p) for p in DEFAULT]
    seen, rows = set(), []
    for p in paths:
        if not os.path.exists(p):
            print(f"# MISSING {p}")
            continue
        raw = open(p, encoding="utf-8", errors="replace").read()
        h = hashlib.sha256(raw.encode()).hexdigest()[:12]
        if h in seen:
            print(f"# dup  {os.path.relpath(p, SNAP)}  sha256:{h} (skipped)")
            continue
        seen.add(h)
        clean = strip_noise(raw)
        name = os.path.basename(p)
        found = list(blocks(clean))
        asm = len(re.findall(r"\bassembly\s*\{", clean))
        print(f"# {os.path.relpath(p, SNAP)}  sha256:{h}  unchecked={len(found)}  assembly={asm}")
        for s, e, body in found:
            flat = " ".join(body.split())
            value = bool(VALUE_ID.search(body) and ARITH.search(body))
            rows.append({"file": name, "line": line_of(raw, s),
                         "fn": enclosing_function(clean, s), "value": value,
                         "body": flat[:160]})
    print("\n# ---- unchecked blocks (all files) ----")
    print(f"{'file':34} {'ln':>6} {'fn':34} {'V':>2}  body")
    for r in rows:
        print(f"{r['file']:34} {r['line']:6} {r['fn'][:34]:34} {'Y' if r['value'] else '.':>2}  {r['body']}")
    n_val = sum(1 for r in rows if r["value"])
    print(f"\n# SUMMARY unchecked_blocks={len(rows)} value_touching={n_val} "
          f"files={len(seen)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
