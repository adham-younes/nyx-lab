#!/usr/bin/env python3
"""M-310 resolution: solc stores a `sig == C.selector` comparison as `iszero(add(sig, -C))`, so the
runtime holds the TWO'S-COMPLEMENT of the selector (2**32 - C), not C.

For every left-aligned bytes4 PUSH32 constant in the deployed router runtime, try to name it as
(a) a selector from the bundle's own methodIdentifiers, or (b) the negation of one.

Read-only. Inputs: /tmp/router-sourcify.json (Sourcify v2 bundle), /tmp/solc-0.8.26.

  BUNDLE=/tmp/router-sourcify.json SOLC=/tmp/solc-0.8.26 python3 findings/harness/router-negated-constants.py
"""
import json
import os
import subprocess

BUNDLE = os.environ.get("BUNDLE", "/tmp/router-sourcify.json")
SOLC = os.environ.get("SOLC", "/tmp/solc-0.8.26")

b = json.load(open(BUNDLE))
code = bytes.fromhex(b["runtimeBytecode"]["onchainBytecode"][2:])

stdin = b["stdJsonInput"]
stdin["settings"]["outputSelection"] = {"*": {"*": ["evm.methodIdentifiers"]}}
out = json.loads(subprocess.run([SOLC, "--standard-json"], input=json.dumps(stdin).encode(),
                                capture_output=True, check=True).stdout)

sel = {}
for path, cs in out["contracts"].items():
    for name, c in cs.items():
        for sig, h in c["evm"]["methodIdentifiers"].items():
            sel.setdefault(int(h, 16), f"{name}.{sig}")

# every PUSH32 whose low 28 bytes are zero -> a left-aligned bytes4 constant
consts = []
i = 0
while i < len(code):
    op = code[i]
    if op == 0x7f and i + 33 <= len(code):
        w = code[i + 1:i + 33]
        if w[4:] == b"\x00" * 28:
            consts.append((i, int.from_bytes(w[:4], "big")))
        i += 33
        continue
    i += 1

print(f"# runtime {len(code)} B | left-aligned bytes4 PUSH32 constants: {len(consts)}")
named = neg = unknown = 0
rows = []
for off, v in consts:
    n = (0x100000000 - v) & 0xFFFFFFFF
    if v in sel:
        named += 1
        rows.append((off, v, "selector", sel[v]))
    elif n in sel:
        neg += 1
        rows.append((off, v, f"NEGATED(2^32-0x{v:08x}=0x{n:08x})", sel[n]))
    else:
        unknown += 1
        rows.append((off, v, "unresolved", ""))

print(f"# selector={named}  negated={neg}  unresolved={unknown}\n")
for off, v, kind, name in sorted(rows):
    print(f"  0x{off:04x}  0x{v:08x}  {kind:34} {name}")

print("\n## the five M-310 constants")
for c in ["e4340da9", "4928bf86", "b0639519", "fb4c5519", "07b540e8"]:
    v = int(c, 16)
    n = (0x100000000 - v) & 0xFFFFFFFF
    print(f"  0x{c}  positive_in_code={code.hex().find(c):>6}  "
          f"negated=0x{n:08x}  negated_in_code={code.hex().find('%08x' % n):>6}  name={sel.get(v, '?')}")
