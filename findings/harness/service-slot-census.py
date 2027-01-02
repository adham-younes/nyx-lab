#!/usr/bin/env python3
"""Class C-139: the DELEGATECALLED services' literal storage-slot surface.

S165/C-138 closed "no literal slot outside the declared base chain" for the 13
in-scope runtimes. It could not see seam (k)(ii): the services the router
DELEGATECALLs are not among those 13 addresses, yet their code executes in the
ROUTER's storage context, so the router's effective storage surface is larger
than its own 20,089 B dispatcher. This harness measures that surface with the
same disassembly lens, on a different address set, and with a different
property:

    property C-139: every flat-space (StorageId) word a delegatecalled service
    touches is a word that service's own function group owns, and no service
    reachable from a permissionless selector writes a governance word
    (Owner=0, AppointedOwner=1, Paused=2, PauseGuardian=3, AmmPoolsParams=8,
    AssetGovernancePoolConfig=11).

Routes out of the property (rule 126):
  R1  service writes a literal governance ordinal (SSTORE slot 1_000_000+n, n in
      {0,1,2,3,8,11})                       -> privilege escalation candidate
  R2  service reads a governance ordinal and branches on it -> gate bypass
  R3  literal slot outside both the base chain (<1000) and the flat space
                                             -> UNCLASSIFIED (content is read)
  R4  slot computed at run time (mapping / loop) -> DYNAMIC, counted only
  R5  the selector -> service dispatch is not a constant (target read from
      storage and mutable by a low-privilege caller) -> arbitrary delegatecall

Instrument limits, inherited and stated: cannot follow a computed slot, cannot
do per-function reachability (an SSTORE site is attributed to the whole runtime,
not to the selector that reaches it), and CALL/STATICCALL targets are reported
as counts, never resolved.

Read-only by construction: eth_getCode + eth_call + eth_getStorageAt.

    RPC=https://eth.drpc.org python3 findings/harness/service-slot-census.py [--head N]
"""
import importlib.util
import json
import os
import sys

from Crypto.Hash import keccak

_here = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location(
    "census", os.path.join(_here, "runtime-slot-literal-census.py")
)
census = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(census)

rpc = census.rpc
disasm = census.disasm
literal_slots = census.literal_slots
classify = census.classify
flat_base_pushes = census.flat_base_pushes
STORAGE_ID = census.STORAGE_ID
SLOT_BASE = census.SLOT_BASE

ROUTER = "0x16d104009964e694761C0bf09d7Be49B7E3C26fd"
GOVERNANCE_ORDINALS = {0: "Owner", 1: "AppointedOwner", 2: "Paused", 3: "PauseGuardian",
                       8: "AmmPoolsParams", 11: "AssetGovernancePoolConfig"}

GETTERS = [
    ("ammPoolsService", "ammPoolsService()"),
    ("ammOpenSwapService", "ammOpenSwapService()"),
    ("ammCloseSwapServiceUsdc", "ammCloseSwapServiceUsdc()"),
    ("ammCloseSwapServiceUsdt", "ammCloseSwapServiceUsdt()"),
    ("ammCloseSwapServiceDai", "ammCloseSwapServiceDai()"),
    ("ammGovernanceService", "ammGovernanceService()"),
    ("stakeService", "stakeService()"),
    ("flowService", "flowService()"),
    ("ammPoolsLens", "ammPoolsLens()"),
    ("ammPoolsLensBaseV1", "ammPoolsLensBaseV1()"),
    ("ammSwapsLens", "ammSwapsLens()"),
    ("ammCloseSwapLens", "ammCloseSwapLens()"),
    ("assetManagementLens", "assetManagementLens()"),
    ("liquidityMiningLens", "liquidityMiningLens()"),
    ("powerTokenLens", "powerTokenLens()"),
]


def selector(sig):
    k = keccak.new(digest_bits=256)
    k.update(sig.encode())
    return "0x" + k.hexdigest()[:8]


def main():
    head = int(rpc("eth_blockNumber", []), 16)
    if "--head" in sys.argv:
        head = int(sys.argv[sys.argv.index("--head") + 1], 0)
    print(f"# service-slot-census head={head} rpc={census.RPC} router={ROUTER}")

    # L0: resolve the address set on-chain, from the router's own getters.
    resolved = []
    for label, sig in GETTERS:
        try:
            out = rpc("eth_call", [{"to": ROUTER, "data": selector(sig)}, hex(head)])
        except Exception as e:  # a getter that reverts is reported, never skipped
            print(f"RESOLVE {label:24s} {selector(sig)} -> ERROR {e}")
            continue
        addr = "0x" + out[-40:]
        resolved.append((label, addr, sig))
        print(f"RESOLVE {label:24s} {selector(sig)} -> {addr}")

    print("\n# L1 disassembly (literal slot lens, same instrument as S165/C-138)")
    rows = []
    for label, addr, _sig in resolved:
        code = bytes.fromhex(rpc("eth_getCode", [addr, hex(head)])[2:])
        if not code:
            print(f"\n== {label} {addr}  NO CODE at head")
            continue
        lit, dyn = literal_slots(code)
        ops = {}
        for pc, op, imm in disasm(code):
            ops[op] = ops.get(op, 0) + 1
        per = {}
        for pc, kind, slot, width in lit:
            per.setdefault((slot, classify(slot)), []).append((pc, kind, width))
        print(f"\n== {label} {addr}  runtime={len(code)}B  literal={len(lit)} dynamic={len(dyn)}"
              f"  DELEGATECALL={ops.get(0xF4,0)} CALL={ops.get(0xF1,0)} STATICCALL={ops.get(0xFA,0)}")
        for (slot, cls), sites in sorted(per.items()):
            name = STORAGE_ID.get(slot - SLOT_BASE, "") if cls == "R2_IPOR_ID" else ""
            kinds = ",".join(sorted({s[1] for s in sites}))
            print(f"   {cls:15s} slot={slot:<16d} n={len(sites):<2d} {kinds:12s} {name}")
        fb = flat_base_pushes(code)
        print("   flat_base_pushes=" + str(len(fb)) + " " +
              " ".join(f"pc={p} val={v} next=0x{n:02x}" for p, v, n in fb))
        writes = sorted({s for (s, _c), sites in per.items() if any(x[1] == "SSTORE" for x in sites)})
        gov_writes = [s for s in writes if s - SLOT_BASE in GOVERNANCE_ORDINALS and classify(s) == "R2_IPOR_ID"]
        ordinals = sorted({s - SLOT_BASE for s in writes if classify(s) == "R2_IPOR_ID"})
        print(f"   SSTORE literal slots={writes}")
        print(f"   SSTORE flat ordinals={[(o, STORAGE_ID.get(o,'?')) for o in ordinals]}")
        print(f"   R1_GOVERNANCE_WRITE={[(s, GOVERNANCE_ORDINALS[s-SLOT_BASE]) for s in gov_writes]}")
        uncl = sorted({s for s, c in per if c == "R4_UNCLASSIFIED"})
        print(f"   R4_UNCLASSIFIED={len(uncl)}")
        for slot in uncl:
            v = rpc("eth_getStorageAt", [addr, hex(slot), hex(head)])
            print(f"      slot 0x{slot:064x} n={len(per[(slot,'R4_UNCLASSIFIED')])} value@head={v}")
        rows.append((label, addr, len(code), len(lit), len(dyn), len(uncl), ordinals, gov_writes))

    print("\n# SUMMARY")
    print(f"services_resolved={len(resolved)} services_with_code={len(rows)}"
          f" literal_sites={sum(r[3] for r in rows)} dynamic_sites={sum(r[4] for r in rows)}")
    tot_gov = sum(len(r[7]) for r in rows)
    print(f"R1_GOVERNANCE_WRITES_TOTAL={tot_gov}  R3_UNCLASSIFIED_TOTAL={sum(r[5] for r in rows)}")
    for label, addr, n, l, d, u, ords, gov in rows:
        print(f"   {label:26s} {addr} code={n:6d}B literal={l:3d} dynamic={d:3d}"
              f" ordinals_written={ords} gov_writes={len(gov)} unclassified={u}")
    os.makedirs("findings/snapshots/s139-service-slots", exist_ok=True)
    with open("findings/snapshots/s139-service-slots/services.json", "w") as f:
        json.dump({"head": head, "router": ROUTER,
                   "rows": [{"label": r[0], "address": r[1], "code": r[2], "literal": r[3],
                             "dynamic": r[4], "unclassified": r[5],
                             "ordinals_written": r[6],
                             "gov_writes": r[7]} for r in rows]}, f, indent=1)


if __name__ == "__main__":
    main()
