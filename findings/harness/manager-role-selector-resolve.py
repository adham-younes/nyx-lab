#!/usr/bin/env python3
"""s140 / closes the one open datum of the s139 authority probe (brief item (c)).

The s139 probe found 9 of 28 PUSH4 constants in the stETH AM `WithdrawManager`
(0xad88f4…ee79) answer a non-zero role through `getTargetFunctionRole`, but the
selector -> signature map for those nine was UNRESOLVED.  This resolves it with
three independent lenses and cross-checks them:

  L1 STRUCTURE - instruction-walk PUSH4 census (skipping PUSH immediates, rule 203),
                 plus the disagreement count against a naive byte scan, so the
                 "28" figure inherited from s139 is checked rather than assumed.
  L2 SOURCE    - Sourcify v2 verified ABI of the manager -> signature per selector.
                 A PUSH4 that is not an ABI function selector is named as such.
  L3 ON-CHAIN  - the AccessManager's OWN answer: getTargetFunctionRole(manager, sel)
                 -> role, plus getRoleGrantDelay / getRoleAdmin for that role, and
                 hasRole(role, candidate) for the accounts that matter.  A role held
                 by nobody is a dead gate; a role held by the fee setter is a live one.

Read-only: eth_getCode / eth_call only.  No tx, no fork, no gate operation.

usage: RPC=https://eth.drpc.org python3 findings/harness/manager-role-selector-resolve.py [block]
"""
import json
import os
import sys
import urllib.request

from Crypto.Hash import keccak

RPC = os.environ.get("RPC", "https://eth.drpc.org")
MANAGER = "0xad88f84c152f9a65f71472235f9e8f3f63abee79"   # stETH AM WithdrawManager (S111)
AM = "0xa3281cd6a4b7e4d324ba06be334861e867fa7238"        # AccessManager (S111)
ZERO = "0x" + "0" * 40

CANDIDATES = [
    ("operator/fee setter 0x6d3b…e6e6", "0x6d3be3f86fb1139d0c9668bd552f05fcb643e6e6"),
    ("proxy owner 0xD92E…D248", "0xD92E9F039E4189c342b4067CC61f5d063960D248"),
    ("poolsTreasuryManager 0xb7be…3459", "0xb7be82790d40258fd028beef2f2007dc044f3459"),
    ("stETH AM vault 0xB8a4…715E", "0xB8a451107A9f87FDe481D4D686247D6e43Ed715e"),
    ("stETH AmmTreasury 0x6339…EE4E", "0x63395EDAF74a80aa1155dB7Cd9BBA976a88DeE4E"),
    ("WithdrawManager self", "0xad88f84c152f9a65f71472235f9e8f3f63abee79"),
    ("AccessManager self", AM),
    ("CONTROL 0x…DeaDBeef", "0x00000000000000000000000000000000DeaDBeef"),
]


def k256(b):
    h = keccak.new(digest_bits=256)
    h.update(b)
    return h.digest()


def sel(sig):
    return "0x" + k256(sig.encode())[:4].hex()


def rpc(method, params):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    req = urllib.request.Request(RPC, body, {"content-type": "application/json",
                                            "user-agent": "nyx/1.0"})
    with urllib.request.urlopen(req, timeout=120) as r:
        out = json.loads(r.read())
    if "error" in out:
        raise RuntimeError(f"{method}: {out['error']}")
    return out["result"]


def call_ok(to, data, block, frm=ZERO):
    try:
        out = rpc("eth_call", [{"from": frm, "to": to, "data": data}, hex(block)])
        return True, out
    except Exception as e:  # noqa: BLE001 - revert data is the measurement
        return False, str(e).replace("eth_call: ", "")


def w(v):
    return hex(v)[2:].rjust(64, "0")


def disasm(code):
    """(pc, op, imm) for every instruction, pushing past PUSH immediates."""
    i, n = 0, len(code)
    while i < n:
        op = code[i]
        if 0x60 <= op <= 0x7F:
            k = op - 0x5F
            yield i, op, code[i + 1:i + 1 + k]
            i += 1 + k
        else:
            yield i, op, b""
            i += 1


def push4_walk(code):
    """PUSH4 sites found by instruction walk: {selector_hex: [pcs]}."""
    out = {}
    for pc, op, imm in disasm(code):
        if op == 0x63 and len(imm) == 4:
            out.setdefault(imm.hex(), []).append(pc)
    return out


def push4_naive(code):
    """Naive `code[i]==0x63` byte scan (the s139 shape) - kept only to quantify it."""
    return {code[i + 1:i + 5].hex() for i in range(len(code) - 4) if code[i] == 0x63}


def sourcify_abi(addr):
    url = (f"https://sourcify.dev/server/v2/contract/1/{addr}?fields=abi")
    req = urllib.request.Request(url, headers={"user-agent": "nyx/1.0"})
    with urllib.request.urlopen(req, timeout=90) as r:
        d = json.loads(r.read())
    return d


def sig_of(entry):
    return entry["name"] + "(" + ",".join(i["type"] for i in entry["inputs"]) + ")"


def main():
    head = int(rpc("eth_blockNumber", []), 16)
    block = int(sys.argv[1], 16) if len(sys.argv) > 1 else head
    print(f"# head={head} pin={block} rpc={RPC}")

    code = bytes.fromhex(rpc("eth_getCode", [MANAGER, hex(block)])[2:])
    print(f"# manager {MANAGER} runtime len={len(code)} B")

    ok, ret = call_ok(MANAGER, sel("getPlasmaVaultAddress()"), block)
    if ok and ret not in ("0x", ""):
        pv = "0x" + ret[2:][24:].lower()
        CANDIDATES.append((f"PlasmaVault getPlasmaVaultAddress() = {pv}", pv))
        print(f"# manager.getPlasmaVaultAddress() = {pv}  (added to the hasRole candidate set)")
    else:
        print(f"# manager.getPlasmaVaultAddress() UNREADABLE: {ret[:90]}")

    walk = push4_walk(code)
    naive = push4_naive(code)
    print(f"# L1 PUSH4 sites (instruction walk) = {sum(len(v) for v in walk.values())} "
          f"over {len(walk)} distinct constants; naive byte scan = {len(naive)} distinct; "
          f"only-in-naive = {sorted(naive - set(walk))}")

    abi = sourcify_abi(MANAGER)
    fns = [e for e in abi["abi"] if e["type"] == "function"]
    abi_map = {sel(sig_of(e))[2:]: sig_of(e) for e in fns}
    print(f"# L2 Sourcify match={abi.get('match')} runtimeMatch={abi.get('runtimeMatch')} "
          f"verifiedAt={abi.get('verifiedAt')} functions={len(fns)}")
    in_abi = [s for s in walk if s in abi_map]
    print(f"# L1xL2 dispatch alignment: {len(in_abi)} of {len(fns)} ABI selectors found as "
          f"PUSH4; {len([s for s in abi_map if s not in walk])} ABI selectors absent from the "
          f"PUSH4 set")

    # ---- L3: the AccessManager's own role map for every PUSH4 constant ----
    role_sel = sel("getTargetFunctionRole(address,bytes4)")
    gated, ungated, nonabi = [], [], []
    for s in sorted(walk):
        ok, ret = call_ok(AM, role_sel + w(int(MANAGER, 16)) + s.ljust(64, "0"), block)
        if not ok:
            print(f"   0x{s} getTargetFunctionRole REVERT {ret[:90]}")
            continue
        role = int(ret, 16) if ret not in ("0x", "") else None
        name = abi_map.get(s, "NOT_AN_ABI_SELECTOR")
        rec = (s, name, role, walk[s])
        (gated if role else (nonabi if name == "NOT_AN_ABI_SELECTOR" else ungated)).append(rec)

    print(f"\n# GATED ({len(gated)}):  selector  role  pcs  signature")
    roles = {}
    for s, name, role, pcs in gated:
        roles.setdefault(role, []).append(name)
        gd_ok, gd = call_ok(AM, sel("getRoleGrantDelay(uint64)") + w(role), block)
        ad_ok, ad = call_ok(AM, sel("getRoleAdmin(uint64)") + w(role), block)
        print(f"   0x{s} role={role:4d} grantDelay={int(gd,16) if gd_ok else '?'} "
              f"admin={int(ad,16) if ad_ok else '?'} pcs={pcs} {name}")

    print(f"\n# UNGATED but ABI ({len(ungated)}): "
          f"{[(s, n) for s, n, _, _ in ungated]}")
    print(f"# PUSH4 not in ABI ({len(nonabi)}): {[(s, p) for s, _, _, p in nonabi]}")

    # ---- who holds each gated role? the gate's OWN answer ----
    print("\n# ROLE HOLDERS (hasRole -> isMember, since, currentDelay, pendingDelay)")
    for role in sorted(roles):
        row = []
        for label, who in CANDIDATES:
            ok, ret = call_ok(AM, sel("hasRole(uint64,address)") + w(role) + w(int(who, 16)),
                              block)
            if not ok:
                row.append(f"{label}=RV")
                continue
            ws = [int(ret[2:][i:i + 64], 16) for i in range(0, len(ret[2:]), 64)]
            row.append(f"{label}={'MEMBER' if ws and ws[0] else 'no'}")
        print(f"   role {role:4d} gates {roles[role]}")
        print("      " + " | ".join(row))

    # ---- canCall: the gate's verdict for the operator on every gated selector ----
    print("\n# canCall(operator, manager, selector) + canCall(CONTROL, ...) - the gate's answer")
    cc = sel("canCall(address,address,bytes4)")
    op = int("0x6d3be3f86fb1139d0c9668bd552f05fcb643e6e6", 16)
    ctrl = int("0x00000000000000000000000000000000DeaDBeef", 16)
    for s, name, role, pcs in gated:
        ok1, r1 = call_ok(AM, cc + w(op) + w(int(MANAGER, 16)) + s.ljust(64, "0"), block)
        ok2, r2 = call_ok(AM, cc + w(ctrl) + w(int(MANAGER, 16)) + s.ljust(64, "0"), block)
        print(f"   0x{s} role={role:4d} operator={'TRUE' if ok1 and int(r1, 16) else 'false' if ok1 else 'RV'} "
              f"control={'TRUE' if ok2 and int(r2, 16) else 'false' if ok2 else 'RV'} {name}")

    # ---- ADMIN CHAIN: who could ever grant the roles nobody holds? ----
    print("\n# ADMIN CHAIN (role -> admin -> ... -> 0) with candidate membership")
    admin = {}
    for role in sorted(set(roles) | {0, 1, 2, 100, 200, 901, 902}):
        ok, ret = call_ok(AM, sel("getRoleAdmin(uint64)") + w(role), block)
        admin[role] = int(ret, 16) if ok else None
    chain_rows = []
    for role in sorted(roles):
        path, cur, seen = [], role, set()
        while cur is not None and cur not in seen:
            seen.add(cur)
            path.append(cur)
            cur = admin.get(cur)
        holders = {}
        for r in path:
            for label, who in CANDIDATES:
                ok, ret = call_ok(AM, sel("hasRole(uint64,address)") + w(r) + w(int(who, 16)),
                                  block)
                if ok and ret not in ("0x", ""):
                    ws = [int(ret[2:][i:i + 64], 16) for i in range(0, len(ret[2:]), 64)]
                    if ws and ws[0]:
                        holders.setdefault(label, []).append(r)
        chain_rows.append({"role": role, "chain": path, "holders": holders})
        print(f"   role {role:4d} chain {path} holders {holders or 'NONE of the probed set'}")

    out = {
        "head": head, "pin": block, "manager": MANAGER, "access_manager": AM,
        "admin_chain": chain_rows,
        "push4_walk_count": sum(len(v) for v in walk.values()),
        "push4_distinct": len(walk), "push4_naive_distinct": len(naive),
        "abi_functions": len(fns),
        "gated": [{"selector": s, "role": r, "signature": n, "pcs": p}
                  for s, n, r, p in gated],
        "ungated": [{"selector": s, "signature": n, "pcs": p} for s, n, _, p in ungated],
        "not_abi": [{"selector": s, "pcs": p} for s, _, _, p in nonabi],
        "role_to_functions": {str(k): v for k, v in roles.items()},
    }
    os.makedirs("findings/snapshots/s140-role-selectors", exist_ok=True)
    with open("findings/snapshots/s140-role-selectors/role-selectors.json", "w") as f:
        json.dump(out, f, indent=2)
    print("\n# wrote findings/snapshots/s140-role-selectors/role-selectors.json")


if __name__ == "__main__":
    main()
