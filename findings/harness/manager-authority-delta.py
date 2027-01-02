#!/usr/bin/env python3
"""s142 / M-622..M-624: 3-tick authority DELTA probe - membership only, no re-resolve.

S167/M-612..M-616 resolved the WithdrawManager role map once (three agreeing lenses).
That resolution is a measurement, not a per-tick obligation: what can change between
ticks is (i) a role membership, (ii) a target->role mapping, (iii) the manager or
AccessManager code.  This probe reads only those (~40 eth_calls), never the bytecode.

  A. SHAPE   - manager code size + runtime keccak, AccessManager address (authority()).
  B. MAPPING - every selector is derived from the Sourcify ABI of the manager, never
               typed by hand: a hand-typed signature produces an unmapped selector that
               answers role 0 and masquerades as a mapping delta (s142 re-witnessed this).
               The live table is diffed against the s140 baseline snapshot on disk.
  C. MATRIX  - hasRole(role, candidate) over the NAMED candidate set (rule 80: a named
               negative is a measurement).  CONTROL rows must be false.
  D. DELAY   - getRoleGrantDelay for every role seen in B.

Read-only: eth_call / eth_getCode / Sourcify GET only.  No transaction, no fork.
usage: RPC=https://eth.drpc.org python3 manager-authority-delta.py [block]
"""
import json
import os
import sys
import urllib.request

from Crypto.Hash import keccak

RPC = os.environ.get("RPC", "https://eth.drpc.org")
SOURCIFY = "https://sourcify.dev/server/v2/contract/1/{}?fields=abi"
MGR = "0xad88f84c152f9a65f71472235f9e8f3f63abee79"
AM = "0xa3281cd6a4b7e4d324ba06be334861e867fa7238"
STETH_AM_VAULT = "0xb8a451107a9f87fde481d4d686247d6e43ed715e"  # getPlasmaVaultAddress() (S168)
SETTER_EOA = "0x6d3be3f86fb1139d0c9668bd552f05fcb643e6e6"
POOLS_EOA = "0xb7be82790d40258fd028beef2f2007dc044f3459"
CONTROL_EOA = "0x00000000000000000000000000000000DeaDBeef"
ZERO = "0x0000000000000000000000000000000000000000"
BASELINE = "findings/snapshots/s140-role-selectors/role-selectors.json"

CANDIDATES = [
    ("stETH-AM-vault", STETH_AM_VAULT),
    ("setter-EOA", SETTER_EOA),
    ("pools-EOA", POOLS_EOA),
    ("manager", MGR),
    ("CONTROL-DeadBeef", CONTROL_EOA),
    ("CONTROL-zero", ZERO),
]


def keccak_hex(data):
    k = keccak.new(digest_bits=256)
    k.update(data)
    return k.hexdigest()


def selector(sig):
    return "0x" + keccak_hex(sig.encode())[:8]


def rpc(method, params, _id=[0]):
    _id[0] += 1
    req = urllib.request.Request(
        RPC,
        data=json.dumps({"jsonrpc": "2.0", "id": _id[0], "method": method, "params": params}).encode(),
        headers={"content-type": "application/json", "user-agent": "nyx-readonly/1.0"},
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        out = json.load(r)
    if "error" in out:
        raise RuntimeError(f"{method}: {out['error']}")
    return out["result"]


def call(to, data, block):
    return rpc("eth_call", [{"to": to, "data": data}, block])


def word(x):
    return f"{x:064x}"


def addr_word(a):
    return a.lower().replace("0x", "").rjust(64, "0")


def abi_selectors(addr):
    with urllib.request.urlopen(
        urllib.request.Request(SOURCIFY.format(addr), headers={"user-agent": "nyx-readonly/1.0"}), timeout=90
    ) as r:
        blob = json.load(r)
    abi = blob.get("abi") or blob.get("result", {}).get("abi") or []
    out = {}
    for item in abi:
        if item.get("type") != "function":
            continue
        sig = f"{item['name']}({','.join(i['type'] for i in item.get('inputs', []))})"
        out[sig] = selector(sig)
    return out


def main():
    block = sys.argv[1] if len(sys.argv) > 1 else hex(int(rpc("eth_blockNumber", []), 16) - 1)
    if not block.startswith("0x"):
        block = hex(int(block))
    print(f"# authority delta @ block {int(block, 16)} ({block}) rpc={RPC}")

    code = rpc("eth_getCode", [MGR, block])
    print(f"A manager code={len(code[2:]) // 2} B keccak=0x{keccak_hex(bytes.fromhex(code[2:]))}")
    auth = call(MGR, selector("authority()"), block)
    am_addr = "0x" + auth[-40:]
    print(f"A manager.authority()={am_addr} expected={AM} agree={am_addr.lower() == AM.lower()}")
    print(f"A AccessManager code={len(rpc('eth_getCode', [AM, block])[2:]) // 2} B")

    try:
        sels = abi_selectors(MGR)
        print(f"B ABI functions={len(sels)}")
    except Exception as e:  # noqa: BLE001 - a failed fetch must never read as "no gated function"
        sels = {}
        print(f"B ABI FETCH FAILED: {e}")

    live = {}
    for sig, s in sorted(sels.items()):
        res = call(AM, selector("getTargetFunctionRole(address,bytes4)") + addr_word(MGR) + s[2:].ljust(64, "0"), block)
        role = int(res, 16)
        live[sig] = (s, role)
        if role:
            print(f"B GATED {sig:52s} sel={s} role={role}")
    if not sels:
        print("B UNMEASURED mapping (ABI unavailable) - not a zero")

    base = {}
    try:
        with open(BASELINE) as fh:
            for g in json.load(fh).get("gated", []):
                base[g["signature"]] = (g["selector"], g["role"])
    except Exception as e:  # noqa: BLE001
        print(f"B baseline unreadable: {e}")
    delta = 0
    for sig, (s, role) in live.items():
        if sig in base:
            if base[sig][1] != role or base[sig][0].lower().removeprefix("0x") != s.removeprefix("0x"):
                print(f"B DELTA {sig}: baseline {base[sig]} -> live sel={s} role={role}")
                delta += 1
        elif role:
            print(f"B NEW-GATED {sig} role={role}")
            delta += 1
    print(
        f"B mapping deltas={delta} baseline_sigs_missing={[s for s in base if s not in live]} "
        f"gated_live={sum(1 for _, r in live.values() if r)} gated_base={len(base)}"
    )

    roles = sorted({r for _, r in live.values() if r} | {1})
    members = []
    for role in roles:
        for name, acct in CANDIDATES:
            res = call(AM, selector("hasRole(uint64,address)") + word(role) + addr_word(acct), block)
            hm = int(res[2:66], 16) if len(res) >= 66 else None
            dly = int(res[66:130], 16) if len(res) >= 130 else None
            if hm:
                members.append((role, name, acct, dly))
            print(f"C role {role:3d} {name:18s} isMember={hm} delay={dly}")

    for role in roles:
        res = call(AM, selector("getRoleGrantDelay(uint64)") + word(role), block)
        print(f"D role {role:3d} grantDelay={int(res, 16)}")

    print("MEMBERS " + ("; ".join(f"{r}:{n}({a})" for r, n, a, _ in members) if members else "none"))
    print(f"CONTROL leaks={sum(1 for m in members if 'CONTROL' in m[1])} (must be 0)")


if __name__ == "__main__":
    main()
