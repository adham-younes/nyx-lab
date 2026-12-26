#!/usr/bin/env python3
"""S31 / full pause census over EVERY routed state-changing selector.

Why: S23's pause census (findings/harness/swap-pause-census.py) covered 10 hand-picked swap
selectors, and S13's dispatch TSV carries 37 non-canonical selectors (struct type names such as
`AmmTypes.RiskIndicatorsInputs` were hashed literally). This harness:
  1. canonicalises struct-typed parameters and recomputes every selector,
  2. proves the router implementation really routes it (PUSH4 immediate in runtime code),
  3. reads the pause flag two independent ways:
       (a) storage: RouterFunctionPaused mapping, slot 1000005
           key = keccak256(bytes32(bytes4 << 224) ++ uint256(1000005))
       (b) eth_call router.paused(bytes4) (routed view)

Read-only: eth_getCode + eth_getStorageAt + eth_call. No transaction, no fork, no gate operation.

usage: python3 full-pause-census.py [block]
"""
import json
import os
import sys
import urllib.request

from Crypto.Hash import keccak

RPC = os.environ.get("RPC", "https://ethereum-rpc.publicnode.com")
ROUTER = "0x16d104009964e694761C0bf09d7Be49B7E3C26fd"
ROUTER_IMPL = "0xcc735caf5354415308dbd826e9734a70b69461d6"
PAUSED_SLOT = 1000005
TSV = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                   "..", "snapshots", "20261225T0100Z", "router-dispatch-census.tsv")

RI = "(uint256,uint256,uint256,int256,uint256,uint256,uint256,bytes)"
STRUCTS = {
    "AmmTypes.RiskIndicatorsInputs": RI,
    "AmmTypes.CloseSwapRiskIndicatorsInput": f"({RI},{RI})",
}


def keccak_hex(data: bytes) -> bytes:
    h = keccak.new(digest_bits=256)
    h.update(data)
    return h.digest()


def selector(sig: str) -> str:
    return "0x" + keccak_hex(sig.encode())[:4].hex()


def canonical(sig: str) -> str:
    for name, expansion in STRUCTS.items():
        sig = sig.replace(name, expansion)
    return sig


def rpc(method, params):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    req = urllib.request.Request(RPC, body, {"content-type": "application/json",
                                             "user-agent": "curl/8.5.0"})
    with urllib.request.urlopen(req, timeout=90) as r:
        out = json.loads(r.read())
    if "error" in out:
        raise RuntimeError(f"{method}: {out['error']}")
    return out["result"]


def routed_selectors(code_hex: str) -> set:
    """Selectors the implementation actually compares calldata against.

    The 0.8.26 build emits PUSH32 with the selector left-aligned (mask compare), so a
    `PUSH4` scan finds nothing; accept both encodings.
    """
    code = bytes.fromhex(code_hex[2:] if code_hex.startswith("0x") else code_hex)
    out, i = set(), 0
    while i < len(code):
        op = code[i]
        if 0x60 <= op <= 0x7F:  # PUSH1..PUSH32
            n = op - 0x5F
            imm = code[i + 1:i + 1 + n]
            if n == 4:
                out.add("0x" + imm.hex())
            elif n == 32 and imm[4:] == b"\x00" * 28:
                out.add("0x" + imm[:4].hex())
            i += 1 + n
        else:
            i += 1
    return out


def pause_slot(sel_hex: str) -> str:
    key = bytes.fromhex(sel_hex[2:]).ljust(32, b"\x00") + PAUSED_SLOT.to_bytes(32, "big")
    return "0x" + keccak_hex(key).hex()


def main():
    block = sys.argv[1] if len(sys.argv) > 1 else "latest"
    if block != "latest":
        block = hex(int(block))
    print(f"# block={block} rpc={RPC} router={ROUTER} impl={ROUTER_IMPL} pauseSlot={PAUSED_SLOT}")
    code = rpc("eth_getCode", [ROUTER_IMPL, block])
    routed_set = routed_selectors(code)
    print(f"# impl runtime {len(code) // 2 - 1} bytes, {len(routed_set)} routeable selector constants")

    rows = [l.rstrip("\n").split("\t") for l in open(TSV)][1:]
    paused, live, unrouted = [], [], []
    for sig, _sel_tsv, guard, _ in rows:
        if guard == "none(view)":
            continue
        sig = canonical(sig)
        sel = selector(sig)
        routed = sel in routed_set
        stored = int(rpc("eth_getStorageAt", [ROUTER, pause_slot(sel), block]) or "0x0", 16)
        call = rpc("eth_call", [{"to": ROUTER, "data": selector("paused(bytes4)") + sel[2:].ljust(64, "0")}, block])
        viacall = int(call, 16) if call and call != "0x" else None
        flag = "AGREE" if viacall == stored else f"MISMATCH(call={viacall})"
        print(f"{sel}  {guard:13s} routed={'Y' if routed else 'N'} paused={stored} call={viacall} {flag}  {sig}")
        if not routed:
            unrouted.append(sel)
        (paused if stored else live).append((sel, guard, sig))

    print(f"\n# SUMMARY {len(paused)} paused / {len(live)} not-paused of {len(paused) + len(live)} "
          f"state-changing selectors; {len(unrouted)} not present in impl compare set")
    print("# NOT PAUSED:")
    for sel, guard, sig in live:
        print(f"{sel}  {guard:13s} {sig}")


if __name__ == "__main__":
    main()
