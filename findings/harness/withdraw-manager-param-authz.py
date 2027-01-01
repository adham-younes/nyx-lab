#!/usr/bin/env python3
"""S142 / s115: WHO may move the WithdrawManager's parameters (a surface never probed).

S141 treated the two selectors seen on the manager (`0x103cd6c8`, `0xdaf635de`) as a
"propose -> apply pair 1-2 blocks apart" and called the first a free one-block warning.
The deployed ABI (Sourcify v2) says otherwise: they are `updateRequestFee(uint256)` and
`updateWithdrawFee(uint256)`, i.e. TWO INDEPENDENT SETTERS with their own events
(`RequestFeeUpdated` / `WithdrawFeeUpdated`).  That turns an unexplored question into a
cheap one: what gates them, and can anything other than the sole operator EOA move them?

For every state-changing entry point of interest this probe does, at one pin:

  A. `authority()` (AccessManaged) and the authority's own `canCall(caller,target,sel)`
     for a matrix of callers -- the gate's OWN answer, not an inference from revert text;
  B. a negative `eth_call` of each setter from a random address and from address(0),
     with a POSITIVE CONTROL from the known operator EOA: the probe is only evidence if
     the operator's simulated call does NOT revert (rule 102/121: an unexplained revert
     from the control invalidates the whole column);
  C. the live values (`getWithdrawFee`, `getRequestFee`, `getWithdrawWindow`).

Read-only: eth_call / eth_getCode only.  No tx, no fork.

usage: python3 withdraw-manager-param-authz.py [block]
"""
import json
import os
import sys
import urllib.request

from Crypto.Hash import keccak

RPC = os.environ.get("RPC", "https://eth.drpc.org")
MANAGER = "0xad88f84c152f9a65f71472235f9e8f3f63abee79"
OPERATOR = "0x6d3be3f86fb1139d0c9668bd552f05fcb643e6e6"
RANDOM = "0x" + "00" * 17 + "DeaDBe"  # 40 hex chars, no role, no balance
ZERO = "0x" + "0" * 40
DEAD = "0x000000000000000000000000000000000000dEaD"


def sel(sig):
    k = keccak.new(digest_bits=256)
    k.update(sig.encode())
    return "0x" + k.hexdigest()[:8]


def rpc(method, params):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    req = urllib.request.Request(RPC, body, {"content-type": "application/json",
                                             "user-agent": "curl/8.5.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        out = json.loads(r.read())
    if "error" in out:
        raise RuntimeError(f"{method}: {out['error']}")
    return out["result"]


def call(to, data, block, frm=None):
    tx = {"to": to, "data": data}
    if frm:
        tx["from"] = frm
    return rpc("eth_call", [tx, hex(block)])


def try_call(to, data, block, frm=None):
    try:
        return True, call(to, data, block, frm)
    except Exception as e:  # noqa: BLE001
        msg = str(e)
        return False, msg[:160]


def word(v):
    return hex(v)[2:].rjust(64, "0")


SETTERS = [
    ("updateWithdrawFee(uint256)", 1),
    ("updateRequestFee(uint256)", 1),
    ("updateWithdrawWindow(uint256)", 86400),
    ("updatePlasmaVaultAddress(address)", int("11" * 20, 16)),
    ("setAuthority(address)", int("22" * 20, 16)),
    ("releaseFunds(uint256,uint256)", 0),
    ("requestShares(uint256)", 1),
    ("proxyInitialize(address)", int("33" * 20, 16)),
]
CALLERS = [("operator", OPERATOR), ("random", RANDOM), ("zero", ZERO), ("dead", DEAD)]


FULL = {}


def main():
    block = int(sys.argv[1]) if len(sys.argv) > 1 else int(rpc("eth_blockNumber", []), 16)
    print(f"# withdraw-manager-param-authz manager={MANAGER} block={block} rpc={RPC}")

    auth = call(MANAGER, sel("authority()"), block)
    authority = "0x" + auth[-40:]
    print(f"A. authority() = {authority}")

    for name, sig in [("getWithdrawFee", "getWithdrawFee()"),
                      ("getRequestFee", "getRequestFee()"),
                      ("getWithdrawWindow", "getWithdrawWindow()"),
                      ("getSharesToRelease", "getSharesToRelease()"),
                      ("getPlasmaVaultAddress", "getPlasmaVaultAddress()"),
                      ("getLastReleaseFundsTimestamp", "getLastReleaseFundsTimestamp()")]:
        ok, v = try_call(MANAGER, sel(sig), block)
        print(f"   {name:28s} = {int(v, 16) if ok and v and v != '0x' else ('REVERT ' + v if not ok else v)}")

    # B. gate's own answer
    s_can = sel("canCall(address,address,bytes4)")
    print(f"\nB. authority.canCall(caller, manager, selector)   [canCall sel {s_can}]")
    for sig, _arg in SETTERS:
        s = sel(sig)
        row = []
        for cname, addr in CALLERS:
            data = s_can + word(int(addr, 16)) + word(int(MANAGER, 16)) + s[2:].ljust(64, "0")
            ok, v = try_call(authority, data, block)
            if not ok:
                row.append(f"{cname}=REVERT")
            elif not v or v == "0x":
                row.append(f"{cname}=EMPTY")
            else:
                imm = int(v[2:66], 16) if len(v) >= 66 else None
                delay = int(v[66:130], 16) if len(v) >= 130 else None
                row.append(f"{cname}={bool(imm)}/{delay}")
        print(f"   {sig:32s} {s}  " + "  ".join(row))

    # C. negative call + positive control
    print("\nC. simulated eth_call of each setter (ALLOWED = call did not revert)")
    print(f"   {'selector/function':34s} " + "  ".join(f"{c:>18s}" for c, _ in CALLERS))
    for name, arg in SETTERS:
        s = sel(name)
        ins = name[name.index("(") + 1:name.rindex(")")]
        if ins == "":
            data = s
        elif ins == "address":
            data = s + word(arg)
        elif "," in ins:
            data = s + "".join(word(arg) for _ in ins.split(","))
        else:
            data = s + word(arg)
        cells = []
        for cname, addr in CALLERS:
            ok, v = try_call(MANAGER, data, block, addr)
            cells.append("ALLOWED" if ok else "revert:" + (v.split("reverted:")[-1][:22] if "reverted" in v else v[:22]))
            if name.startswith("updateWithdrawFee"):
                FULL.setdefault(cname, v if not ok else "ALLOWED")
        print(f"   {name:34s} " + "  ".join(f"{c:>18s}" for c in cells))

    print("\n   full revert text per caller for updateWithdrawFee(uint256):")
    for cname, _ in CALLERS:
        print(f"     {cname:9s} {FULL.get(cname)}")

    print("\nNOTE: 'ALLOWED' = the simulated call returned without reverting; it is evidence "
          "about the access modifier only, never about the arithmetic of the argument.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
