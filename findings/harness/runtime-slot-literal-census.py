#!/usr/bin/env python3
"""Class C-138: the DEPLOYED RUNTIME's literal storage-slot surface.

Every class closed so far was measured on the verified SOURCE (Sourcify) or through
public GETTERS (eth_call). Both lenses share one blind spot: a storage word that the
runtime writes with a constant slot but the source never names, and a slot whose
on-chain content contradicts the type the source declares for it. This harness is the
third lens: disassemble the runtime bytecode actually deployed at each in-scope
address, extract every SLOAD/SSTORE whose slot operand is a PUSHed literal, classify
it, and then read that slot on-chain.

Routes out of the property "no value-relevant state lives outside the declared slot
set":
  R1  literal slot < 1000                     -> base-contract chain (Initializable at 0,
                                                 then one slot per base + a 50-slot gap:
                                                 0, 51, 101, 151, 201, 251, 301 ...)
  R2  literal slot in [1_000_000, 1_000_064]  -> IPOR flat StorageId space
                                                 (slot = STORAGE_SLOT_BASE + ordinal)
  R3  EIP-1967 impl/admin/beacon slots        -> proxy machinery
  R4  ANYTHING ELSE                           -> UNCLASSIFIED (the interesting bucket)
  R5  slot reached via a keccak/mapping hash  -> DYNAMIC (counted, not classified)

Instrument limitation, measured and recorded (S165/M-604): a slot computed at run
time - a mapping base (`keccak(key . base)`) or a compiler loop over the flat space
(`PUSH3 1_000_000` + index) - never appears as a literal SLOAD operand, so it lands in
the DYNAMIC bucket. `flat_base_pushes()` prints every push of the flat base with the
opcode that consumes it, which is how the loop form is told apart from a scalar read.

Read-only by construction: eth_getCode + eth_getStorageAt. No transaction, no fork.

    RPC=https://eth.drpc.org python3 findings/harness/runtime-slot-literal-census.py [--head N]
"""
import json
import os
import sys
import urllib.request

RPC = os.environ.get("RPC", "https://eth.drpc.org")
OUT = "findings/snapshots/s138-runtime-slots"

SCOPE = [
    ("IporProtocolRouterEthereum", "0xcc735caf5354415308dbd826e9734a70b69461d6"),
    ("AmmTreasuryBaseV2 stETH", "0x30ae182cc30d312dd4f2824c635b8dc5f805153c"),
    ("AmmTreasuryBaseV2 weETH", "0xb1c0ccb170f0af6ec8ad6a8622d0136fb744f0c0"),
    ("AmmTreasury legacy USDC", "0x866d6c951c4b29120e5a545440280ad8d4a0eb49"),
    ("AmmTreasury legacy USDT", "0xabcb3ad4f5ec4f662c4e253916d952244049a82b"),
    ("AmmStorage legacy USDC", "0x91c35e8edc103468692d2394b48b0b3d228f6ab1"),
    ("AmmStorage legacy USDT", "0x622827f76a106aa9f4399d8e2f5ff9822a593f2e"),
    ("AmmStorageBaseV1 weETH", "0x4f4f1613e9bb13e874d1d066dfeb2aacfe84ef8c"),
    ("AmmStorageBaseV1 stETH", "0x95257efe3ab9d36969d0014553eafcdca594a281"),
    ("ipUSDC", "0x7c0e72f431FD69560D951e4C04A4de3657621a88"),
    ("ipUSDT", "0x9Bd2177027edEE300DC9F1fb88F24DB6e5e1edC6"),
    ("ipweETH", "0xaC5B04988BC71bEE96f8D93040777Db3ef166125"),
    ("ipstETH", "0xc40431b6C510AeB45Fbb5e21E40D49F12b0c1F0c"),
]

# IPOR flat StorageId space: slot = 1_000_000 + ordinal. The two libraries that define
# it agree on ordinals 0..8; StorageLibBaseV1 appends 9..12 (S138 static read).
STORAGE_ID = {
    0: "Owner", 1: "AppointedOwner", 2: "Paused", 3: "PauseGuardian",
    4: "ReentrancyStatus", 5: "RouterFunctionPaused", 6: "AmmSwapsLiquidators",
    7: "AmmPoolsAppointedToRebalance", 8: "AmmPoolsParams",
    9: "MessageSigner", 10: "AssetLensData", 11: "AssetGovernancePoolConfig",
    12: "AssetServices",
}
SLOT_BASE = 1_000_000
EIP1967 = {
    0x360894A13BA1A3210667C828492DB98DCA3E2076CC3735A920A3CA505D382BBC: "impl",
    0xB53127684A568B3173AE13B9F8A6016E243E63B6E8EE1178D6A717850B5D6103: "admin",
    0xA3F0AD74E5423AEBFD80D3EF4346578335A9A72AEAE5EE4E3C1F5C5A1F5C5A1F: "beacon?",
}
BEACON = 0xA3F0AD74E5423AEBFD80D3EF4346578335A9A72AEAE5EE4E3C1F5C5A1F5C5A1F


def rpc(method, params):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    req = urllib.request.Request(
        RPC, data=body, headers={"content-type": "application/json", "user-agent": "nyx/1.0"}
    )
    with urllib.request.urlopen(req, timeout=120) as r:
        j = json.loads(r.read())
    if "error" in j:
        raise RuntimeError(f"{method}: {j['error']}")
    return j["result"]


def disasm(code):
    """Yield (pc, op, imm_bytes) for every instruction, skipping PUSH immediates."""
    i = 0
    n = len(code)
    while i < n:
        op = code[i]
        if 0x60 <= op <= 0x7F:
            k = op - 0x5F
            imm = code[i + 1 : i + 1 + k]
            yield i, op, imm
            i += 1 + k
        else:
            yield i, op, b""
            i += 1


def literal_slots(code):
    """SLOAD/SSTORE sites whose slot operand is the PUSHed literal immediately before.

    Returns (literal_sites, dynamic_sites). `dynamic` = the operand was not a plain
    PUSHn immediately preceding (keccak of a mapping key, a computed slot, a DUP/SWAP
    of an earlier value), i.e. mapping storage - counted, never classified.
    """
    ins = list(disasm(code))
    lit, dyn = [], []
    for idx, (pc, op, imm) in enumerate(ins):
        if op not in (0x54, 0x55):  # SLOAD / SSTORE
            continue
        kind = "SLOAD" if op == 0x54 else "SSTORE"
        prev = ins[idx - 1] if idx else None
        if prev is not None and 0x60 <= prev[1] <= 0x7F and len(prev[2]) <= 8:
            lit.append((pc, kind, int.from_bytes(prev[2], "big"), len(prev[2])))
        else:
            dyn.append((pc, kind))
    return lit, dyn


def classify(slot):
    if slot in EIP1967 or slot == BEACON:
        return "R3_EIP1967"
    if slot < 1000:
        return "R1_BASE_CHAIN"
    if SLOT_BASE <= slot < SLOT_BASE + 64:
        return "R2_IPOR_ID"
    return "R4_UNCLASSIFIED"


def flat_base_pushes(code):
    """Every push of a flat-space base constant, with the opcode that consumes it.

    A scalar read of StorageId N shows as `PUSH3 (1_000_000+N); SLOAD`. A loop or a
    mapping shows the base pushed before an arithmetic/keccak consumer instead.
    """
    ins = list(disasm(code))
    out = []
    for i, (pc, op, imm) in enumerate(ins):
        if not (0x61 <= op <= 0x63):
            continue
        v = int.from_bytes(imm, "big")
        if 999_000 <= v < 1_001_000:
            nxt = ins[i + 1][1] if i + 1 < len(ins) else None
            out.append((pc, v, nxt))
    return out


def main():
    head = int(rpc("eth_blockNumber", []), 16)
    for i, a in enumerate(sys.argv[1:]):
        if a == "--head":
            head = int(sys.argv[i + 2], 0)
    os.makedirs(OUT, exist_ok=True)
    print(f"# runtime-slot-literal-census head={head} rpc={RPC}")
    rows = []
    for label, addr in SCOPE:
        code = bytes.fromhex(rpc("eth_getCode", [addr, hex(head)])[2:])
        lit, dyn = literal_slots(code)
        per = {}
        for pc, kind, slot, width in lit:
            per.setdefault((slot, classify(slot)), []).append((pc, kind, width))
        print(f"\n== {label} {addr}  runtime={len(code)}B  sites: literal={len(lit)} dynamic={len(dyn)}")
        for (slot, cls), sites in sorted(per.items()):
            name = STORAGE_ID.get(slot - SLOT_BASE, "") if cls == "R2_IPOR_ID" else EIP1967.get(slot, "")
            kinds = ",".join(sorted({s[1] for s in sites}))
            print(
                f"   {cls:15s} slot={slot:<14d} 0x{slot:064x} n={len(sites):<2d} {kinds:12s} {name}"
            )
        uncl = sorted({s for s, c in per if c == "R4_UNCLASSIFIED"})
        fb = flat_base_pushes(code)
        print(f"   flat_base_pushes={len(fb)} " + " ".join(f"pc={p} val={v} next=0x{n:02x}" for p, v, n in fb))
        rows.append((label, addr, len(code), len(lit), len(dyn), uncl))
        if uncl:
            for slot in uncl:
                print(f"   !! UNCLASSIFIED 0x{slot:064x} n={len(per[(slot,'R4_UNCLASSIFIED')])}")
            # read the unclassified slots on-chain: content is the whole point
            for slot in uncl:
                v = rpc("eth_getStorageAt", [addr, hex(slot), hex(head)])
                print(f"      value@head = {v}")
        else:
            print("   R4_UNCLASSIFIED: 0")

    print("\n# SUMMARY")
    tot_lit = sum(r[3] for r in rows)
    tot_dyn = sum(r[4] for r in rows)
    tot_uncl = sum(len(r[5]) for r in rows)
    print(f"contracts={len(rows)} literal_sites={tot_lit} dynamic_sites={tot_dyn} unclassified_slots={tot_uncl}")
    for label, addr, n, l, d, u in rows:
        print(f"   {label:26s} code={n:6d}B literal={l:4d} dynamic={d:4d} unclassified={len(u)}")
    with open(os.path.join(OUT, "runtime-slot-literals.json"), "w") as f:
        json.dump(
            {"head": head, "rows": [{"label": r[0], "address": r[1], "code": r[2],
                                     "literal": r[3], "dynamic": r[4],
                                     "unclassified": r[5]} for r in rows]},
            f, indent=1,
        )


if __name__ == "__main__":
    main()
