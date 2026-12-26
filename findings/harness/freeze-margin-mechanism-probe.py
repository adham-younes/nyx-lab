#!/usr/bin/env python3
"""S32: AmmTreasuryBaseV2.getLiquidityPoolBalance() freeze - mechanism proof + reachability margin.

Read-only: eth_call / eth_getStorageAt only. No transaction, no fork, no gate op.

Mechanism (deployed source, AmmTreasuryBaseV2.sol:85-97):
    LP = wad(asset.balanceOf(treasury)) + wad(AM.maxWithdraw(treasury))
         - collatPF - collatRF - iporPublicationFee - treasuryBucket - liquidationDeposits
    .toUint256() reverts when the result is negative -> _provideLiquidity, _redeem,
    _getExchangeRate and the swap paths for that pool revert in the same frame.

S5 left this as a HYPOTHESIS: proving it needed anvil_setStorageAt on a fork. This probe proves it
*without a fork*: an eth_call stateDiff override is applied to the AmmStorage proxy (the contract
whose storage getBalance() reads), so the reverting frame runs on the real deployed bytecode with an
overridden bucket. The override is call-scoped; nothing is written.

Storage layout (measured, not assumed): StorageTypesBaseV1.Balance is four uint128, so the buckets
are two packed words. The (iporPublicationFee | treasury<<128) word is found by exact value match
over slots 0..400, the collat word is the slot below it, and the mapping is then *confirmed* by a
sentinel override re-read through getBalance().

usage: python3 freeze-margin-mechanism-probe.py [block]
"""
import importlib.util
import os
import sys

_here = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("nav", os.path.join(_here, "pools-am-nav-probe.py"))
nav = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(nav)

sel, rpc, words, word, addr_word, as_int = (
    nav.sel, nav.rpc, nav.words, nav.word, nav.addr_word, nav.as_int)
RPC, FROM = nav.RPC, nav.FROM

ROUTER = "0x16d104009964e694761C0bf09d7Be49B7E3C26fd"
EIP1967_IMPL = "0x360894a13ba1a3210667c828492db98dca3e2076cc3735a920a3ca505d382bbc"

POOLS = {
    "stETH": {
        "asset": "0xae7ab96520DE3A18E5e111B5EaAb095312D7fE84",
        "ipToken": "0xc40431b6C510AeB45Fbb5e21E40D49F12b0c1F0c",
        "treasury": "0x63395EDAF74a80aa1155dB7Cd9BBA976a88DeE4E",
        "storage": "0x08a8Ec037DF2e54194B397cd7c761631440197c6",
        "am": "0xB8a451107A9f87FDe481D4D686247D6e43Ed715e",
    },
    "weETH": {
        "asset": "0xCd5fE23C85820F7B72D0926FC9b05b43E359b7ee",
        "ipToken": "0xaC5B04988BC71bEE96f8D93040777Db3ef166125",
        "treasury": "0xcC2fF2D38666723ea56c122097F6215B90d74196",
        "storage": "0x77Fe3a8E8d1d73Df54Ca07674Bf1bD6C5841e3b5",
        "am": "0x087b40429637F5366175b1C9379613b01d00a860",
    },
}

PROXIES = [
    ("router", ROUTER, "0xcc735caf5354415308dbd826e9734a70b69461d6"),
    ("treasury stETH", "0x63395EDAF74a80aa1155dB7Cd9BBA976a88DeE4E", "0x30ae182cc30d312dd4f2824c635b8dc5f805153c"),
    ("treasury weETH", "0xcC2fF2D38666723ea56c122097F6215B90d74196", "0xb1c0ccb170f0af6ec8ad6a8622d0136fb744f0c0"),
    ("treasury USDC", "0x137000352B4ed784e8fa8815d225c713AB2e7Dc9", "0x866d6c951c4b29120e5a545440280ad8d4a0eb49"),
    ("treasury USDT", "0x28BC58e600eF718B9E97d294098abecb8c96b687", "0xabcb3ad4f5ec4f662c4e253916d952244049a82b"),
    ("storage USDC", "0xB3d1c1aB4D30800162da40eb18B3024154924ba5", "0x91c35e8edc103468692d2394b48b0b3d228f6ab1"),
    ("storage USDT", "0x364f116352EB95033D73822bA81257B8c1f5B1CE", "0x622827f76a106aa9f4399d8e2f5ff9822a593f2e"),
    ("storage weETH", "0x77Fe3a8E8d1d73Df54Ca07674Bf1bD6C5841e3b5", "0x4f4f1613e9bb13e874d1d066dfeb2aacfe84ef8c"),
    ("storage stETH", "0x08a8Ec037DF2e54194B397cd7c761631440197c6", "0x95257efe3ab9d36969d0014553eafcdca594a281"),
]


def call(to, data, block, ov=None):
    params = [{"from": FROM, "to": to, "data": data}, hex(block)] + ([ov] if ov else [])
    return rpc("eth_call", params)


def ov_diff(addr, slot_int, value_int):
    return {addr: {"stateDiff": {word(slot_int): word(value_int)}}}


def storage_at(addr, slot_int, block):
    raw = rpc("eth_getStorageAt", [addr, hex(slot_int), hex(block)])
    return int(raw, 16) if raw and raw != "0x" else 0


def find_balance_slot(storage, packed, block):
    for s in range(0, 400):
        if storage_at(storage, s, block) == packed:
            return s
    return None


def main():
    block = int(sys.argv[1]) if len(sys.argv) > 1 else int(rpc("eth_blockNumber", []), 16)
    print(f"# block={block} ({hex(block)}) rpc={RPC}")
    for sig in ("getBalance()", "getLiquidityPoolBalance()", "getAccruedBalance()",
                "getIpTokenExchangeRate(address)"):
        print(f"# sel {sig} = {sel(sig)}")

    print("\n## M-103 implementation slots (EIP-1967) vs S30 baseline")
    changed = 0
    for name, proxy, base in PROXIES:
        impl = "0x" + format(storage_at(proxy, int(EIP1967_IMPL, 16), block), "040x")
        same = impl.lower() == base.lower()
        changed += 0 if same else 1
        print(f"   {name:16s} {proxy} impl={impl} {'SAME' if same else 'CHANGED baseline=' + base}")
    print(f"   -> {len(PROXIES) - changed}/{len(PROXIES)} SAME")

    located = {}
    for name, p in POOLS.items():
        print(f"\n## {name}")
        dec = as_int(call(p["asset"], sel("decimals()"), block))
        float_ = as_int(call(p["asset"], sel("balanceOf(address)") + addr_word(p["treasury"]), block))
        b = [int(x, 16) for x in words(call(p["storage"], sel("getBalance()"), block))]
        cpf, crf, pub, treasury_b, liqdep = b[:5]
        lp_ = as_int(call(p["treasury"], sel("getLiquidityPoolBalance()"), block))
        mw = as_int(call(p["am"], sel("maxWithdraw(address)") + addr_word(p["treasury"]), block))
        shares = as_int(call(p["am"], sel("balanceOf(address)") + addr_word(p["treasury"]), block))
        nav = as_int(call(p["am"], sel("convertToAssets(uint256)") + word(shares), block))
        supply = as_int(call(p["ipToken"], sel("totalSupply()"), block))
        rate = as_int(call(ROUTER, sel("getIpTokenExchangeRate(address)") + addr_word(p["asset"]), block))
        pw = 10 ** dec

        print(f"   decimals={dec} float={float_} ({float_/pw:.18f})")
        print(f"   getBalance() = collatPF {cpf} | collatRF {crf} | iporPublicationFee {pub} | "
              f"treasuryBucket {treasury_b} | liqDeposits {liqdep}")
        print(f"   AM shares={shares} maxWithdraw={mw} convertToAssets={nav} (NAV-maxWithdraw={nav-mw})")
        print(f"   getLiquidityPoolBalance={lp_} ({lp_/pw:.18f})  ipToken.supply={supply}  "
              f"router.getIpTokenExchangeRate={rate}")
        recomputed = float_ + mw - (cpf + crf + pub + treasury_b + liqdep)
        print(f"   recomputed LP = {recomputed}  delta_vs_getter={lp_ - recomputed}")

        lhs = float_ + mw
        rhs = cpf + crf + pub + treasury_b + liqdep
        margin = lhs - rhs
        print(f"   FREEZE MARGIN = {margin} ({margin/pw:.18f}) = "
              f"{margin/lhs*100 if lhs else 0:.4f} % of (float+maxWithdraw)")

        packed = (treasury_b << 128) | pub
        s_pub = find_balance_slot(p["storage"], packed, block) if packed else None
        print(f"   packed (pubFee | treasury<<128) slot scan 0..400 -> {s_pub}")
        if s_pub is None:
            print("   (all buckets zero: no slot to discover; a collateral bucket cannot appear while")
            print("    every openSwap selector is paused - S31/M-099)")
            continue
        s_collat = s_pub - 1
        sentinel = 0xABCDEF123456789
        ret = [int(x, 16) for x in words(call(p["storage"], sel("getBalance()"), block,
                                              ov_diff(p["storage"], s_collat, sentinel)))]
        ok = ret[0] == sentinel and ret[1] == crf and ret[2] == pub and ret[3] == treasury_b
        print(f"   layout: collatWord=slot {s_collat} bucketsWord=slot {s_pub}; sentinel override -> "
              f"getBalance()[0]={ret[0]:#x} (expect {sentinel:#x}), [1..3] unchanged="
              f"{ret[1:4] == [crf, pub, treasury_b]} => mapping {'CONFIRMED' if ok else 'REFUTED'}")
        located[name] = (s_collat, lhs, rhs)

        freeze_cpf = lhs + 1
        try:
            got = call(p["treasury"], sel("getLiquidityPoolBalance()"), block,
                       ov_diff(p["storage"], s_collat, freeze_cpf))
            print(f"   [MECH] collatPF={freeze_cpf} (lhs+1) -> getLiquidityPoolBalance=0x{got} (no revert)")
        except RuntimeError as e:
            print(f"   [MECH] collatPF={freeze_cpf} (lhs+1) -> getLiquidityPoolBalance REVERTS: {e}")
        try:
            got = as_int(call(p["treasury"], sel("getLiquidityPoolBalance()"), block,
                              ov_diff(p["storage"], s_collat, lhs - rhs)))
            print(f"   [BOUND] collatPF=lhs-rhs -> getLiquidityPoolBalance={got} (expect 0)")
        except RuntimeError as e:
            print(f"   [BOUND] collatPF=lhs-rhs -> REVERTS: {e}")

    p = POOLS["stETH"]
    if "stETH" in located:
        s_collat, lhs, rhs = located["stETH"]
        ov = ov_diff(p["storage"], s_collat, lhs + 1)
        print("\n## freeze state (stETH collatPF=lhs+1) observed through the in-scope router")
        for label, to, data in [
            ("router.getIpTokenExchangeRate(stETH)", ROUTER, sel("getIpTokenExchangeRate(address)") + addr_word(p["asset"])),
            ("router.getAmmPoolsLensConfiguration(stETH)", ROUTER, sel("getAmmPoolsLensConfiguration(address)") + addr_word(p["asset"])),
            ("treasury.getLiquidityPoolBalance()", p["treasury"], sel("getLiquidityPoolBalance()")),
            ("treasury.getAccruedBalance()", p["treasury"], sel("getAccruedBalance()")),
        ]:
            try:
                got = call(to, data, block, ov)
                print(f"   {label} -> 0x{got[:66]}")
            except RuntimeError as e:
                print(f"   {label} -> REVERTS: {e}")
        try:
            print(f"   control (no override) router.getIpTokenExchangeRate(stETH) -> "
                  f"{as_int(call(ROUTER, sel('getIpTokenExchangeRate(address)') + addr_word(p['asset']), block))}")
        except RuntimeError as e:
            print(f"   control -> REVERTS: {e}")

    print("\n## bucket writer entry points, probed from an EOA (static: all are onlyRouter)")
    st = POOLS["stETH"]["storage"]
    for label, data in [
        ("updateStorageWhenTransferToTreasuryInternal(uint256)",
         sel("updateStorageWhenTransferToTreasuryInternal(uint256)") + word(1)),
        ("updateStorageWhenTransferToCharlieTreasuryInternal(uint256)",
         sel("updateStorageWhenTransferToCharlieTreasuryInternal(uint256)") + word(1)),
        ("updateStorageWhenOpenSwapPayFixedInternal((...),uint256) 4-byte only",
         sel("updateStorageWhenOpenSwapPayFixedInternal((uint256,uint256,uint256,uint256,uint256,uint256,uint32,uint256,uint256,uint256),uint256)")),
    ]:
        try:
            got = call(st, data, block)
            print(f"   {label} -> 0x{got[:66]}")
        except RuntimeError as e:
            print(f"   {label} -> REVERTS: {e}")


if __name__ == "__main__":
    main()
