#!/usr/bin/env python3
"""S31 / router selector completeness: prove the 110-selector census is (or is not) exhaustive.

The S13 census was produced by parsing `_getRouterImplementation` in the Sourcify source and it
has two defects:
  * 37 of its selectors were hashed with unresolved struct type names (non-canonical), so a probe
    against the chain reads a storage key the router never uses;
  * it misses every selector handled outside that dispatch function (governance entry points and
    the lens getters), so "0 unguarded state-changing selectors of 110" was measured over an
    incomplete set.

This harness works from the deployed bytecode instead:
  1. harvest every 4-byte constant the implementation compares calldata against
     (the 0.8.26 build emits PUSH32 with the selector left-aligned, not PUSH4),
  2. canonicalise the census signatures and match,
  3. classify the remainder as compiler constant / known name / empirically routed,
  4. for the remainder, `eth_call` the proxy with the bare selector: a routed view returns data,
     an unrouted selector returns the router's unknown-selector revert.

Read-only: eth_getCode + eth_call. No transaction, no fork, no gate operation.

usage: python3 router-selector-completeness.py [block]
"""
import json
import os
import sys
import urllib.request

from Crypto.Hash import keccak

RPC = os.environ.get("RPC", "https://ethereum-rpc.publicnode.com")
ROUTER = "0x16d104009964e694761C0bf09d7Be49B7E3C26fd"
ROUTER_IMPL = "0xcc735caf5354415308dbd826e9734a70b69461d6"
TSV = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                   "..", "snapshots", "20261225T0100Z", "router-dispatch-census.tsv")

RI = "(uint256,uint256,uint256,int256,uint256,uint256,uint256,bytes)"
STRUCTS = {
    "AmmTypes.RiskIndicatorsInputs": RI,
    "AmmTypes.CloseSwapRiskIndicatorsInput": f"({RI},{RI})",
}
# 4byte.directory lookups (2026-12-26), compiler/ABI plumbing, and names resolved by hand
NAMES = {
    "08c379a0": "Error(string)", "4e487b71": "Panic(uint256)", "ffffffff": "mask",
    "3659cfe6": "upgradeTo(address)", "4f1ef286": "upgradeToAndCall(address,bytes)",
    "52d1902d": "proxiableUUID()", "8da5cb5b": "owner()", "715018a6": "renounceOwnership()",
    "aaf10f42": "getImplementation()", "59237eba": "paused(bytes4)",
    "04b4c226": "confirmAppointmentToOwnership()", "2f2e4bee": "weEth()",
    "4ce5cc6b": "ammCloseSwapServiceUsdt()", "542d2bf1": "stakeService()",
    "59f41cc9": "ammCloseSwapLens()", "6bd50cef": "getConfiguration()",
    "73a129cc": "ammPoolsLens()", "7c6a87b8": "ammCloseSwapServiceUsdc()",
    "81e1176a": "ammOpenSwapService()", "8adc2cfd": "batchExecutor(bytes[])",
    "91d88cf8": "ammPoolsLensBaseV1()", "99940ece": "stEth()", "a93b3dcd": "liquidityMiningLens()",
    "ac522e24": "removePauseGuardians(address[])", "ac544a04": "unpause(bytes4[])",
    "c43b6687": "addPauseGuardians(address[])", "d2fdb662": "ammCloseSwapServiceDai()",
    "d53a822f": "initialize(bool)", "dcfee2ab": "ammSwapsLens()", "e20953f6": "flowService()",
    "ee138d0f": "usdm()", "f85e61a7": "appointToOwnership(address)", "f8ddf397": "pause(bytes4[])",
    "fa8dea65": "ammPoolsService()", "fad18f1c": "ammGovernanceService()",
    "4261f4d8": "isPauseGuardian(address)", "bfaabe0d": "powerTokenLens()",
    # openchain.xyz lookups; these are the *canonical* selectors of census entries that were
    # hashed with unresolved struct names in S13
    "ddc1b17a": "setAssetLensData(address,(uint8,address,address,address,address,address))",
    "d851cbda": "getClosingSwapDetails(address,address,uint8,uint256,uint256,((uint256,uint256,uint256,int256,uint256,uint256,uint256,bytes),(uint256,uint256,uint256,int256,uint256,uint256,uint256,bytes)))",
    "046df835": "getOfferedRate(address,uint8,uint256,(uint256,uint256,uint256,int256,uint256,uint256,uint256,bytes),(uint256,uint256,uint256,int256,uint256,uint256,uint256,bytes))",
    "2ac27826": "setAmmGovernancePoolConfiguration(address,(uint8,address,address,address,address,address,address,address))",
    "671be917": "setAssetServices(address,(address,address,address))",
}


def keccak_hex(data: bytes) -> bytes:
    h = keccak.new(digest_bits=256)
    h.update(data)
    return h.digest()


def selector(sig: str) -> str:
    return keccak_hex(sig.encode())[:4].hex()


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
        raise RuntimeError(json.dumps(out["error"]))
    return out["result"]


def constants(code_hex: str) -> set:
    code = bytes.fromhex(code_hex[2:] if code_hex.startswith("0x") else code_hex)
    out, i = set(), 0
    while i < len(code):
        op = code[i]
        if 0x60 <= op <= 0x7F:
            n = op - 0x5F
            imm = code[i + 1:i + 1 + n]
            if n == 4:
                out.add(imm.hex())
            elif n == 32 and imm[4:] == b"\x00" * 28:
                out.add(imm[:4].hex())
            i += 1 + n
        else:
            i += 1
    return out


def revert_text(err) -> str:
    data = err.get("data") or ""
    body = bytes.fromhex(data[2:]) if data.startswith("0x") else b""
    if body[:4].hex() == "08c379a0" and len(body) >= 68:
        off = int.from_bytes(body[4:36], "big")
        ln = int.from_bytes(body[36:68], "big")
        return body[36 + off:36 + off + ln].decode(errors="replace")
    return f"raw {data[:80]}" if data else (err.get("message") or "")[:80]


def main():
    block = sys.argv[1] if len(sys.argv) > 1 else "latest"
    if block != "latest":
        block = hex(int(block))
    code = rpc("eth_getCode", [ROUTER_IMPL, block])
    consts = constants(code)
    census = {selector(canonical(row.split("\t")[0])): row.split("\t")[0]
              for row in list(open(TSV))[1:]}
    print(f"# block={block} impl={ROUTER_IMPL} constants={len(consts)} census={len(census)}")

    extra = sorted(c for c in consts if c not in census)
    tally = {"compiler/abi": 0, "routed-view": 0, "gate-revert": 0, "not-routed": 0}
    print("\n# constants outside the S13 census")
    for c in extra:
        name = NAMES.get(c, "?")
        if name in ("Error(string)", "Panic(uint256)", "mask", "upgradeTo(address)",
                    "upgradeToAndCall(address,bytes)", "proxiableUUID()", "owner()",
                    "renounceOwnership()", "getImplementation()"):
            print(f"{c}  COMPILER/ABI   {name}")
            tally["compiler/abi"] += 1
            continue
        try:
            res = rpc("eth_call", [{"to": ROUTER, "data": "0x" + c}, block])
            verdict = "ROUTED view " + (res[:66] if res and res != "0x" else "(empty)")
            tally["routed-view"] += 1
        except RuntimeError as exc:
            verdict = "REVERT " + revert_text(json.loads(str(exc)))
            tally["not-routed" if "IPOR_012" in verdict else "gate-revert"] += 1
        print(f"{c}  {name if name != '?' else '(unnamed)':30s} {verdict}")

    print(f"\n# SUMMARY constants={len(consts)} census={len(census)} extra={len(extra)} {tally}")


if __name__ == "__main__":
    main()
