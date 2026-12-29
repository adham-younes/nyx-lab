#!/usr/bin/env python3
"""S97 / s70: can value move inside an IPOR AM vault during a flow through an in-scope pool?

`PlasmaVault.withdraw()` calls `_withdrawFromMarkets(assets_+10, idle)` whenever
`assets_ >= idle`; that path runs `PlasmaVaultMarketsLib.withdrawFromMarkets`, which loops over
`getInstantWithdrawalFuses()` (slot CFG_PLASMA_VAULT_INSTANT_WITHDRAWAL_FUSES_ARRAY), then
`updateMarketsBalances` -> `AssetDistributionProtectionLib.checkLimits`. Those are the only
functions that can move or re-value assets during a withdraw. This probe measures, per vault,
at ONE pin:

  A. EIP-1967 impl, asset(), idle = asset.balanceOf(vault), totalAssets(), totalSupply()
  B. instant-withdrawal fuse array: length + every element (the value-moving set)
  C. supply fuse array (CFG_FUSES_ARRAY): length + every element
  D. market accounting: sum of totalAssetsInMarket(1..N), and the identity
     totalAssets() == idle + sum(markets)   (a break here is phantom/understated NAV)
  E. market-limits sentinel `limitInPercentage[0]` (MARKET_LIMITS mapping) + per-market limits

Slots are taken from the verified Sourcify sources of each build, not assumed:
  stETH build  matchId 23839746 (65 sources)  - findings/snapshots/s70-20261229T0542Z/
  USDC build   matchId  5453398 (47 sources)  - findings/snapshots/s95-20261229T0504Z/
Both builds declare the same FuseStorageLib / PlasmaVaultStorageLib slot constants (checked).

Read-only: eth_call / eth_getStorageAt only. No transaction, no fork.
usage: python3 am-market-surface.py [block]
"""
import importlib.util
import os
import sys

_here = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("nav", os.path.join(_here, "pools-am-nav-probe.py"))
nav = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(nav)

rpc = nav.rpc
keccak256 = nav.keccak256

S_INSTANT_FUSES = 0xd243afa3da07e6bdec20fdd573a17f99411aa8a62ae64ca2c426d3a86ae0ac00
S_SUPPLY_FUSES = 0xad43e358bd6e59a5a0c80f6bf25fa771408af4d80f621cdc680c8dfbf607ab00
S_MARKET_LIMITS = 0xc2733c187287f795e2e6e84d35552a190e774125367241c3e99e955f4babf000
S_EIP1967_IMPL = 0x360894a13ba1a3210667c828492db98dca3e2076cc3735a920a3ca505d382bbc

STETH = "0xae7ab96520DE3A18E5e111B5EaAb095312D7fE84"
USDC = "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48"
USDT = "0xdAC17F958D2ee523a2206206994597C13D831ec7"
DAI = "0x6B175474E89094C44Da98b954EedeAC495271d0F"
WEETH = "0xCd5fE23C85820F7B72D0926FC9b05b43E359b7ee"

# (name, vault, share holder = the in-scope AmmTreasury that owns the shares, asset, decimals, build)
VAULTS = [
    ("stETH", "0xb8a451107a9f87fde481d4d686247d6e43ed715e",
     "0x63395EDAF74a80aa1155dB7Cd9BBA976a88DeE4E", STETH, 18, "23839746"),
    ("weETH", "0x087b40429637F5366175b1C9379613b01d00a860",
     "0xcC2fF2D38666723ea56c122097F6215B90d74196", WEETH, 18, "? (stETH family)"),
    ("USDC", "0x43Ee0243eA8CF02f7087d8B16C8D2007CC9c7cA2",
     "0x137000352B4ed784e8fa8815d225c713AB2e7Dc9", USDC, 6, "5453398"),
    ("USDT", "0xAbAb980f0eCB232D52f422C6B68D25C3d0c18E3e",
     "0x28BC58e600eF718B9E97d294098abecb8c96b687", USDT, 6, "5453248"),
    ("DAI", "0x20e934c725b6703f0ac696f1689008057db9ac44", None, DAI, 18, "5453xxx"),
]

MAX_MARKET_ID = 12


def sel(sig):
    return "0x" + keccak256(sig.encode()).hex()[:8]


def enc_uint(x):
    return hex(int(x))[2:].rjust(64, "0")


def enc_addr(a):
    return a.lower()[2:].rjust(64, "0")


def as_addr(w):
    return "0x" + hex(int(w))[2:].rjust(40, "0")[-40:]


def call_raw(to, data, block, frm=None):
    p = {"to": to, "data": data}
    if frm:
        p["from"] = frm
    try:
        return rpc("eth_call", [p, block]), None
    except RuntimeError as e:
        return None, str(e)[:200]


def u(to, sig, args=(), block="latest"):
    r, err = call_raw(to, sel(sig) + "".join(args), block)
    if err:
        return "ERR:" + err[:90]
    return int(r, 16) if r not in ("0x", "") else 0


def sto(addr, slot, block):
    return int(rpc("eth_getStorageAt", [addr, hex(int(slot)), block]), 16)


def array_len(addr, slot, block):
    return sto(addr, slot, block)


def array_elem(addr, slot, i, block):
    base = int.from_bytes(keccak256(int(slot).to_bytes(32, "big")), "big")
    return sto(addr, base + i, block)


def mapping_val(addr, slot, key, block):
    base = int.from_bytes(keccak256(int(key).to_bytes(32, "big") + int(slot).to_bytes(32, "big")), "big")
    return sto(addr, base, block)


def main():
    arg = sys.argv[1] if len(sys.argv) > 1 else None
    bh = int(arg) if arg and arg != "latest" else int(rpc("eth_blockNumber", []), 16)
    block = hex(bh)
    print(f"# S97 am-market-surface  block={bh} ({block})  eth_call/getStorageAt only, no tx")
    print("# slots: instantFuses=0xd243afa3..ac00 supplyFuses=0xad43e358..ab00 "
          "marketLimits=0xc2733c18..f000 (verified in both Sourcify builds)")
    for name, vault, tre, asset, dec, build in VAULTS:
        print(f"\n===== {name} vault={vault} build={build} asset={asset} dec={dec}")
        impl = as_addr(sto(vault, S_EIP1967_IMPL, block))
        a = u(vault, "asset()", (), block)
        idle = u(asset, "balanceOf(address)", [enc_addr(vault)], block)
        ta = u(vault, "totalAssets()", (), block)
        ts = u(vault, "totalSupply()", (), block)
        print(f"  A. impl                 = {impl}")
        print(f"     asset()              = {as_addr(a) if isinstance(a, int) else a}"
              f" ({'MATCH' if isinstance(a, int) and as_addr(a).lower() == asset.lower() else 'DIFF'})")
        print(f"     idle (asset.balanceOf)= {idle}  ({idle / 10**dec:.6f})" if isinstance(idle, int) else f"     idle = {idle}")
        print(f"     totalAssets()        = {ta}  ({ta / 10**dec:.6f})" if isinstance(ta, int) else f"     totalAssets = {ta}")
        print(f"     totalSupply()        = {ts}")

        # B. instant-withdrawal fuses = the value-moving set on withdraw()
        n_inst = array_len(vault, S_INSTANT_FUSES, block)
        print(f"  B. instant-withdrawal fuses = {n_inst}  (slot CFG_PLASMA_VAULT_INSTANT_WITHDRAWAL_FUSES_ARRAY)")
        inst = [as_addr(array_elem(vault, S_INSTANT_FUSES, i, block)) for i in range(min(n_inst, 10))]
        for i, f in enumerate(inst):
            mid = u(f, "MARKET_ID()", (), block)
            print(f"       [{i}] {f}  MARKET_ID()={mid}")
        if n_inst == 0:
            print("       => PlasmaVaultMarketsLib.withdrawFromMarkets loops 0 times: no delegatecall, no value moved")

        # C. supply fuses
        n_sup = array_len(vault, S_SUPPLY_FUSES, block)
        sup = [as_addr(array_elem(vault, S_SUPPLY_FUSES, i, block)) for i in range(min(n_sup, 10))]
        print(f"  C. supply fuses             = {n_sup}  (slot CFG_FUSES_ARRAY)")
        for i, f in enumerate(sup):
            print(f"       [{i}] {f}  MARKET_ID()={u(f, 'MARKET_ID()', (), block)}")

        # D. market accounting identity over the ACTUAL market ids (from the fuses) + 1..MAX
        mk = {}
        probe = u(vault, "totalAssetsInMarket(uint256)", [enc_uint(1)], block)
        if isinstance(probe, str) and probe.startswith("ERR"):
            print("  D. totalAssetsInMarket   SELECTOR ABSENT in this build")
        else:
            ids = set(range(1, MAX_MARKET_ID + 1))
            for f in inst + sup:
                mid = u(f, "MARKET_ID()", (), block)
                if isinstance(mid, int) and mid < 2**64:   # MAX_UINT ids are not enumerable market slots
                    ids.add(mid)
            for mid in sorted(ids):
                v = u(vault, "totalAssetsInMarket(uint256)", [enc_uint(mid)], block)
                if isinstance(v, int) and v:
                    mk[mid] = v
            sm = sum(mk.values())
            print(f"  D. sum totalAssetsInMarket over {len(ids)} candidate ids = {sm}")
            print(f"     non-zero ids: {mk if mk else '(all zero)'}")
            if isinstance(ta, int) and isinstance(idle, int):
                print(f"     identity totalAssets - (idle + markets) = {ta - (idle + sm)}"
                      f"   {'HOLDS' if ta == idle + sm else 'RESIDUAL (ids outside the candidate set)'}")

        # E. market limits protection
        sentinel = mapping_val(vault, S_MARKET_LIMITS, 0, block)
        print(f"  E. limits sentinel limitInPercentage[0] = {sentinel}"
              f"  ({'ACTIVATED' if sentinel else 'not activated -> checkLimits returns immediately'})")
        for mid in sorted(set(list(mk) + [m for m in
                                          [u(f, "MARKET_ID()", (), block) for f in inst + sup]
                                          if isinstance(m, int) and m])):
            lim = mapping_val(vault, S_MARKET_LIMITS, mid, block)
            print(f"       limitInPercentage[{mid}] = {lim}")
        if tre:
            shares = u(vault, "balanceOf(address)", [enc_addr(tre)], block)
            mw = u(vault, "maxWithdraw(address)", [enc_addr(tre)], block)
            print(f"  F. treasury {tre}")
            print(f"     shares={shares}  maxWithdraw={mw}"
                  + (f"  ({mw / 10**dec:.6f})" if isinstance(mw, int) else ""))
            if isinstance(shares, int) and shares and isinstance(ta, int) and isinstance(ts, int) and ts:
                print(f"     treasury NAV = shares*TA/TS = {shares * ta // ts}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
