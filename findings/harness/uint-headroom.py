#!/usr/bin/env python3
"""uint128 headroom of every narrowing-cast destination word, at head.

Companion to narrowing-cast-census.py (class C-135). The census shows every narrowing
cast in the in-scope code is `SafeCast.toUintN` -> revert-on-overflow, so a silent
truncation cannot occur; what remains is the opposite failure mode: a *revert* that a
monotone accumulator can reach. This measures that distance in units of the pool.

Field order is read from the VERIFIED SOURCE, never guessed:
  legacy AmmStorage.getBalance()            -> (totalCollateralPayFixed, totalCollateralReceiveFixed,
                                                liquidityPool, vault)                     [AmmStorage.sol:128]
  legacy getBalancesForOpenSwap()           -> (tcPF, totalNotionalPF, tcRF, totalNotionalRF, liquidityPool)
  AmmStorageBaseV1.getBalance()             -> (tcPF, tcRF, iporPublicationFee, treasury,
                                                totalLiquidationDepositBalance)          [AmmStorageBaseV1.sol:5198]
  AmmStorageBaseV1.getBalancesForOpenSwap() -> (tcPF, totalNotionalPF, tcRF, totalNotionalRF)

    python3 findings/harness/uint-headroom.py [block]
Read-only: eth_call only. Selectors computed by keccak, never typed.
"""
import json
import os
import sys
import urllib.request

RPC = os.environ.get("RPC", "https://eth.drpc.org")
U128 = (1 << 128) - 1
U32 = (1 << 32) - 1
CAP = U32 * 10**18  # maxLiquidityPoolBalance, read from param-watch

LEGACY_BAL = ["totalCollateralPayFixed", "totalCollateralReceiveFixed", "liquidityPool", "vault"]
LEGACY_OPEN = ["totalCollateralPayFixed", "totalNotionalPayFixed", "totalCollateralReceiveFixed",
               "totalNotionalReceiveFixed", "liquidityPool"]
BASE_BAL = ["totalCollateralPayFixed", "totalCollateralReceiveFixed", "iporPublicationFee", "treasury",
            "totalLiquidationDepositBalance"]
BASE_OPEN = ["totalCollateralPayFixed", "totalNotionalPayFixed", "totalCollateralReceiveFixed",
             "totalNotionalReceiveFixed"]

STORAGES = [
    ("AmmStorage legacy USDC", "0xB3d1c1aB4D30800162da40eb18B3024154924ba5", "legacy"),
    ("AmmStorage legacy USDT", "0x364f116352EB95033D73822bA81257B8c1f5B1CE", "legacy"),
    ("AmmStorageBaseV1 weETH (proxy)", "0x77Fe3a8E8d1d73Df54Ca07674Bf1bD6C5841e3b5", "base"),
    ("AmmStorageBaseV1 stETH (IMPL, own storage)", "0x95257efe3ab9d36969d0014553eafcdca594a281", "base"),
]


def keccak_sel(sig):
    from Crypto.Hash import keccak

    h = keccak.new(digest_bits=256)
    h.update(sig.encode())
    return "0x" + h.hexdigest()[:8]


def rpc(method, params):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    req = urllib.request.Request(RPC, data=body,
                                 headers={"content-type": "application/json", "user-agent": "nyx/1.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        j = json.loads(r.read())
    if "error" in j:
        raise RuntimeError(j["error"])
    return j["result"]


def words(hexdata):
    h = hexdata[2:] if hexdata.startswith("0x") else hexdata
    return [int(h[i:i + 64], 16) for i in range(0, len(h), 64)]


def main():
    block = sys.argv[1] if len(sys.argv) > 1 else "latest"
    tag = hex(int(block)) if block != "latest" else "latest"
    head = int(rpc("eth_blockNumber", []), 16)
    print(f"# uint-headroom rpc={RPC} head={head} ({hex(head)}) pin={block}")
    sel = {"bal": keccak_sel("getBalance()"), "open": keccak_sel("getBalancesForOpenSwap()")}
    print(f"# selectors getBalance()={sel['bal']} getBalancesForOpenSwap()={sel['open']}")

    for label, addr, kind in STORAGES:
        names_bal = LEGACY_BAL if kind == "legacy" else BASE_BAL
        names_open = LEGACY_OPEN if kind == "legacy" else BASE_OPEN
        print(f"\n=== {label} {addr}")
        got = {}
        for k, names in (("bal", names_bal), ("open", names_open)):
            try:
                w = words(rpc("eth_call", [{"to": addr, "data": sel[k]}, tag]))
            except Exception as e:  # noqa: BLE001 - UNMEASURED, never 0
                print(f"  {k} UNMEASURED {e!r}")
                continue
            print(f"  {k}: words={len(w)} (expect {len(names)})")
            for i, v in enumerate(w[:len(names)]):
                got[names[i]] = v
                print(f"    [{i}] {names[i]:<28} = {v}")
        lp = got.get("liquidityPool")
        scale = lp if lp else max(got.values() or [0])
        print(f"  SCALE = {scale} ('liquidityPool' exposed={lp is not None})")
        for nm, v in got.items():
            if lp is not None and nm == "liquidityPool":
                continue
            hr = U128 - v
            ratio = (hr / scale) if scale else float("nan")
            print(f"    {nm:<28} headroom={hr:,} = {ratio:,.1f} x scale | {hr / U128:.6f} of uint128")

    print("\n# REFERENCE BOUNDS")
    print(f"# uint128_max            = {U128}")
    print(f"# maxLiquidityPoolBalance= {CAP} = (2^32-1)*1e18")
    print(f"# uint128_max / cap      = {U128 / CAP:,.4f}")


if __name__ == "__main__":
    main()
