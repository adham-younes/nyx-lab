#!/usr/bin/env python3
"""S36: watch the router's MUTABLE wiring, which no impl-slot watch can see.

Read-only: eth_call / eth_getStorageAt / eth_getCode. No transaction, no fork.

Why this dimension exists: the standing watch pins the EIP-1967 impl slot of the
in-scope proxies. Every swap/provide/redeem the router performs is a delegatecall
to an address read from router storage, not from a proxy slot:

  * `getConfiguration()` -> 18 immutable pointers (lenses, legacy services,
    governance, flow, stake, the three asset sentinels) baked into the router impl;
  * `StorageLibBaseV1.AssetServices` mapping at slot 1,000,012 -> per-asset
    (ammPoolsService, ammOpenSwapService, ammCloseSwapService) for stETH/weETH;
  * `getAmmGovernancePoolConfiguration(asset)` -> (asset, decimals, ammStorage,
    ammTreasury, ammAssetManagement, poolsTreasury, poolsTreasuryManager,
    charlieTreasury, charlieTreasuryManager).

The owner can change the last two with `setAssetServices` / `setAmmGovernancePoolConfiguration`
while every proxy impl slot stays identical, so a green impl-slot pin alone does not
prove the executed code and the accounting contracts are unchanged. This probe closes
that gap: it re-reads all three views and diffs them against the S2/S20 baseline.

usage: python3 wiring-watch-pin.py [block]
"""
import importlib.util
import os
import sys

_here = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("nav", os.path.join(_here, "pools-am-nav-probe.py"))
nav = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(nav)
sel, rpc, addr_word, keccak256 = nav.sel, nav.rpc, nav.addr_word, nav.keccak256

ROUTER = "0x16d104009964e694761C0bf09d7Be49B7E3C26fd"
FROM = "0x000000000000000000000000000000000000dEaD"
ASSETS = {
    "stETH": "0xae7ab96520DE3A18E5e111B5EaAb095312D7fE84",
    "weETH": "0xCd5fE23C85820F7B72D0926FC9b05b43E359b7ee",
    "USDC": "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48",
    "USDT": "0xdAC17F958D2ee523a2206206994597C13D831ec7",
}
CFG_NAMES = [
    "ammSwapsLens", "ammPoolsLens", "ammPoolsLensBaseV1", "assetManagementLens",
    "ammOpenSwapService", "ammCloseSwapServiceUsdt", "ammCloseSwapServiceUsdc",
    "ammCloseSwapServiceDai", "ammCloseSwapLens", "ammPoolsService",
    "ammGovernanceService", "liquidityMiningLens", "powerTokenLens", "flowService",
    "stakeService", "stEth", "weEth", "usdm",
]
GOV_NAMES = [
    "asset", "decimals", "ammStorage", "ammTreasury", "ammAssetManagement",
    "ammPoolsTreasury", "ammPoolsTreasuryManager", "charlieTreasury",
    "charlieTreasuryManager",
]

# Baseline = S2/M-003 (getConfiguration) + S20/M-052 (AssetServices, governance config).
CFG_BASE = {
    "ammSwapsLens": "0x476c44e60a377c1d23877e9dd2955c384b2dcd8c",
    "ammPoolsLens": "0x1f44c5ada019cbb0729e277775877ccdb940e04a",
    "ammPoolsLensBaseV1": "0xce96800a16791d68ee96706915ead714d67db70d",
    "assetManagementLens": "0x1d4c4c07e34a6b43f104204d243aae084d5f6e09",
    "ammOpenSwapService": "0x4ef45eccc64e4bb36b9c46b9ad353855a48016d1",
    "ammCloseSwapServiceUsdt": "0x11a02a63e9142ed929b9fd95357762fc7bab56f9",
    "ammCloseSwapServiceUsdc": "0x9a9f60349e2da59250433276b3ef474f1f69f8e8",
    "ammCloseSwapServiceDai": "0x735b3fbc2ea7fce1b4e17d9e50eceafe4e6fc3d9",
    "ammCloseSwapLens": "0x066cbd24d8285e25cb38222ea669735bdebbaac2",
    "ammPoolsService": "0x912ae5d95bd86f4ae6e580a0fa14a124c998f337",
    "ammGovernanceService": "0xb64f71300626499d3d9f8e87bfa34f50c75f0470",
    "liquidityMiningLens": "0x769d54d25dd9da2159fa690e67b27484eeb39e98",
    "powerTokenLens": "0x5a4fc8f98ca356b7e957d18c155bc62e32d21ec3",
    "flowService": "0xd3486d81d52b52125b9fb1ae9d674645ece665ac",
    "stakeService": "0x3790383f8685b439391dc1bc56f7b3f82236f6c7",
    "stEth": "0xae7ab96520de3a18e5e111b5eaab095312d7fe84",
    "weEth": "0xcd5fe23c85820f7b72d0926fc9b05b43e359b7ee",
    "usdm": "0x59d9356e565ab3a36dd77763fc0d87feaf85508c",
}
SERVICES_BASE = {  # AssetServices[asset] = (pools, openSwap, closeSwap)
    "stETH": ("0xcd96ba8995e6e0146df363b80e6f1f2b93fbebbc",
              "0x0ccccdc5b809c71ce5cd298907aad117513ab361",
              "0xa07f30cb9797b537f7bc4739477ab3a650292734"),
    "weETH": ("0x6966defb920d4d0aa8886feddc7f84e1b1c5a318",
              "0x0000000000000000000000000000000000000000",
              "0x0000000000000000000000000000000000000000"),
    "USDC": ("0x0000000000000000000000000000000000000000",) * 3,
    "USDT": ("0x0000000000000000000000000000000000000000",) * 3,
}
TREASURY = "0x558c8eb91f6fd83fc5c995572c3515e2daf7b7e0"
TREASURY_MGR = "0xb7be82790d40258fd028beef2f2007dc044f3459"
CHARLIE = "0x75dc10597861b687ea1c6f955cdda0c913e2299f"
GOV_BASE = {
    "stETH": ("0xae7ab96520de3a18e5e111b5eaab095312d7fe84", 18,
              "0x08a8ec037df2e54194b397cd7c761631440197c6",
              "0x63395edaf74a80aa1155db7cd9bba976a88dee4e",
              "0xb8a451107a9f87fde481d4d686247d6e43ed715e"),
    "weETH": ("0xcd5fe23c85820f7b72d0926fc9b05b43e359b7ee", 18,
              "0x77fe3a8e8d1d73df54ca07674bf1bd6c5841e3b5",
              "0xcc2ff2d38666723ea56c122097f6215b90d74196",
              "0x087b40429637f5366175b1c9379613b01d00a860"),
    "USDC": ("0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48", 6,
             "0xb3d1c1ab4d30800162da40eb18b3024154924ba5",
             "0x137000352b4ed784e8fa8815d225c713ab2e7dc9",
             "0x43ee0243ea8cf02f7087d8b16c8d2007cc9c7ca2"),
    "USDT": ("0xdac17f958d2ee523a2206206994597c13d831ec7", 6,
             "0x364f116352eb95033d73822ba81257b8c1f5b1ce",
             "0x28bc58e600ef718b9e97d294098abecb8c96b687",
             "0xabab980f0ecb232d52f422c6b68d25c3d0c18e3e"),
}


def call(to, data, block):
    return rpc("eth_call", [{"from": FROM, "to": to, "data": data}, hex(block)])


def mapping_base(asset, slot):
    return "0x" + keccak256(bytes.fromhex(addr_word(asset)) + slot.to_bytes(32, "big")).hex()


def main():
    block = int(sys.argv[1]) if len(sys.argv) > 1 else int(rpc("eth_blockNumber", []), 16)
    print(f"# block={block} rpc={nav.RPC}")
    changed = []

    print("\n[A] router.getConfiguration() vs S2/M-003")
    raw = call(ROUTER, sel("getConfiguration()"), block)
    h = raw[2:]
    w = [h[i:i + 64] for i in range(0, len(h), 64)]
    cfg = {}
    for name, x in zip(CFG_NAMES, w):
        cfg[name] = "0x" + x[24:]
        exp = CFG_BASE.get(name)
        tag = "SAME" if exp == cfg[name] else ("CHANGED" if exp else "NEW")
        if tag != "SAME":
            changed.append(f"config.{name}")
        print(f"   {name:26s} {cfg[name]} {tag}")

    print("\n[B] AssetServices[asset] (router slot 1000012) vs S20/M-052")
    for asset, addr in ASSETS.items():
        base = int(mapping_base(addr, 1000012), 16)
        got = tuple("0x" + rpc("eth_getStorageAt", [ROUTER, hex(base + i), hex(block)])[-40:]
                    for i in range(3))
        ok = got == SERVICES_BASE[asset]
        if not ok:
            changed.append(f"AssetServices.{asset}")
        print(f"   {asset:6s} pools={got[0]} openSwap={got[1]} closeSwap={got[2]} "
              f"{'SAME' if ok else 'CHANGED'}")

    print("\n[C] getAmmGovernancePoolConfiguration(asset) vs S20/M-052")
    gsel = sel("getAmmGovernancePoolConfiguration(address)")
    for asset, addr in ASSETS.items():
        raw = call(ROUTER, gsel + addr_word(addr), block)
        h = raw[2:]
        w = [h[i:i + 64] for i in range(0, len(h), 64)]
        got = ("0x" + w[0][24:], int(w[1], 16), "0x" + w[2][24:], "0x" + w[3][24:], "0x" + w[4][24:])
        tail = ("0x" + w[5][24:], "0x" + w[6][24:], "0x" + w[7][24:], "0x" + w[8][24:])
        ok = got == GOV_BASE[asset] and tail == (TREASURY, TREASURY_MGR, CHARLIE, TREASURY_MGR)
        if not ok:
            changed.append(f"govConfig.{asset}")
        print(f"   {asset:6s} {dict(zip(GOV_NAMES[:5], got))}")
        print(f"          poolsTreasury={tail[0]} mgr={tail[1]} charlie={tail[2]} mgr={tail[3]} "
              f"{'SAME' if ok else 'CHANGED'}")

    print("\n[D] executed-code identity: bytes + keccak256(eth_getCode) of every wired target")
    targets = {}
    for name, ptr in cfg.items():
        if name in ("stEth", "weEth", "usdm"):
            continue
        targets[name] = ptr
    for asset, svc in SERVICES_BASE.items():
        for i, role in enumerate(("pools", "openSwap", "closeSwap")):
            if int(svc[i], 16):
                targets[f"{asset}.{role}"] = svc[i]
    for name in sorted(targets):
        code = rpc("eth_getCode", [targets[name], hex(block)])
        body = bytes.fromhex(code[2:])
        print(f"   {name:26s} {targets[name]} bytes={len(body):5d} "
              f"keccak=0x{keccak256(body).hex() if body else '0' * 64}")

    print("\nWIRING " + ("GREEN - every pointer matches the S2/S20 baseline"
                         if not changed else "CHANGED: " + ", ".join(changed)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
