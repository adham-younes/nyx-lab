#!/usr/bin/env python3
"""S26 / M-081..M-086: is the stETH AM vault's exit wall a misconfiguration or design?

Read-only: eth_call only (no transaction, no fork).

M-081/M-082 measured that IERC4626.withdraw() from the in-scope AMM treasury pays
only the vault's idle stETH and reverts Error("BALANCE_EXCEEDED") above it, while
maxWithdraw() reports 100% of NAV.  This probe decides payability:

  1. bracket the exact withdraw bound (idle) and the vault's NAV,
  2. enumerate what the vault exposes for liquidity (markets / fuse surface),
  3. check whether the in-scope treasury has ANY asynchronous exit path
     (request / redeemFromRequest / claim) -- if not, the AMM's only exit is the
     synchronous withdraw() and the wall is a hard bound on LP exit,
  4. repeat the bracket on the weETH pool's vault,
  5. sample the idle stock at recent blocks to see if it is replenished.

usage: python3 vault-exit-wall-probe.py [block]
"""
import importlib.util
import json
import os
import sys
import urllib.request

_here = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location(
    "nav", os.path.join(_here, "pools-am-nav-probe.py"))
nav = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(nav)

RPC = nav.RPC
keccak256 = nav.keccak256

STETH_VAULT = "0xb8a451107a9f87fde481d4d686247d6e43ed715e"
WEETH_VAULT = "0x087b40429637F5366175b1C9379613b01d00a860"
STETH_TREASURY = "0x63395edaf74a80aa1155db7cd9bba976a88dee4e"
WEETH_TREASURY = "0x77Fe3a8E8d1d73Df54Ca07674Bf1bD6C5841e3b5"
STETH = "0xae7ab96520de3a18e5e111b5eaab095312d7fe84"
WEETH = "0xCd5fE23C85820F7B72D0926FC9b05b43E359b7ee"


def rpc(method, params):
    return nav.rpc(method, params)


def sel(sig):
    return "0x" + keccak256(sig.encode()).hex()[:8]


def enc_uint(x):
    return hex(int(x))[2:].rjust(64, "0")


def enc_addr(a):
    return a.lower()[2:].rjust(64, "0")


def call_raw(to, data, block="latest", frm=None):
    p = {"to": to, "data": data}
    if frm:
        p["from"] = frm
    try:
        return rpc("eth_call", [p, block]), None
    except RuntimeError as e:
        return None, str(e)[:160]


def call(to, sig, args=(), block="latest", frm=None):
    return call_raw(to, sel(sig) + "".join(args), block, frm)


def u(to, sig, args=(), block="latest", frm=None):
    r, err = call(to, sig, args, block, frm)
    if err:
        return "ERR:" + err[:60]
    return int(r, 16) if r not in ("0x", "") else 0


def a(to, sig, block="latest"):
    r, err = call(to, sig, (), block)
    if err:
        return "ERR"
    return "0x" + r[-40:] if len(r) >= 42 else "0x0"


def bracket(vault, treasury, asset, label, block, lo, hi, steps=80):
    """binary search the largest `withdraw(amount, treasury, treasury)` that does not revert

    steps must exceed log2(hi-lo): a 1 -> 31e18 bracket needs ~75 halvings. With steps=24 the
    loop stops with ~1.85e12 wei of slack and the reported bound is an under-estimate whose
    value is an artefact of the bracket, not of the chain (S91/M-323).
    """
    print(f"\n## {label}: withdraw() bound (owner=treasury {treasury})")
    ok = u(vault, "maxWithdraw(address)", [enc_addr(treasury)], block)
    print(f"   maxWithdraw(treasury)  = {ok}")
    idle = u(asset, "balanceOf(address)", [enc_addr(vault)], block)
    print(f"   idle asset in vault    = {idle}")
    # verify hi reverts and lo does not
    r_lo, e_lo = call_raw(vault, sel("withdraw(uint256,address,address)") +
                          enc_uint(lo) + enc_addr(treasury) + enc_addr(treasury), block, treasury)
    print(f"   withdraw({lo}) from=treasury -> {'OK' if not e_lo else 'REVERT ' + e_lo[:110]}")
    L, H = lo, hi
    r_hi, e_hi = call_raw(vault, sel("withdraw(uint256,address,address)") +
                          enc_uint(H) + enc_addr(treasury) + enc_addr(treasury), block, treasury)
    print(f"   withdraw({H}) from=treasury -> {'OK (bracket invalid)' if not e_hi else 'REVERT (bracket valid) ' + e_hi[:90]}")
    if not e_hi:
        return None
    for _ in range(steps):
        if H - L <= 1:
            break
        M = (L + H) // 2
        r, err = call_raw(vault, sel("withdraw(uint256,address,address)") +
                          enc_uint(M) + enc_addr(treasury) + enc_addr(treasury), block, treasury)
        if err:
            H = M
        else:
            L = M
    print(f"   largest OK withdraw    = {L}   (first reverting = {H})")
    print(f"   bound - idle           = {L - idle if isinstance(idle, int) else 'n/a'}")
    return L


def vault_surface(vault, treasury, asset, label, block):
    print(f"\n## {label} {vault}")
    print("   asset()                =", a(vault, "asset()", block))
    ta = u(vault, "totalAssets()", [], block)
    ts = u(vault, "totalSupply()", [], block)
    sh = u(vault, "balanceOf(address)", [enc_addr(treasury)], block)
    ca = u(vault, "convertToAssets(uint256)", [enc_uint(sh)], block) if isinstance(sh, int) else "ERR"
    idle = u(asset, "balanceOf(address)", [enc_addr(vault)], block)
    print(f"   totalAssets            = {ta}")
    print(f"   totalSupply            = {ts}")
    print(f"   balanceOf(treasury)    = {sh} shares")
    print(f"   convertToAssets(shares)= {ca}")
    print(f"   idle asset in vault    = {idle}")
    print(f"   maxWithdraw(treasury)  = {u(vault, 'maxWithdraw(address)', [enc_addr(treasury)], block)}")
    print(f"   maxRedeem(treasury)    = {u(vault, 'maxRedeem(address)', [enc_addr(treasury)], block)}")
    print(f"   getUnrealizedManagementFee = {u(vault, 'getUnrealizedManagementFee()', [], block)}")
    print(f"   authority()            = {a(vault, 'authority()', block)}")
    return ta, ts, sh, ca, idle


def main():
    block = sys.argv[1] if len(sys.argv) > 1 else "latest"
    head = int(rpc("eth_blockNumber", []), 16)
    blk = hex(int(block)) if str(block).isdigit() else block
    print(f"# block={head} ({blk}) rpc={RPC}")

    st = vault_surface(STETH_VAULT, STETH_TREASURY, STETH, "stETH vault", blk)
    we = vault_surface(WEETH_VAULT, WEETH_TREASURY, WEETH, "weETH vault", blk)

    bracket(STETH_VAULT, STETH_TREASURY, STETH, "stETH vault", blk, 1, 31 * 10**18)
    bracket(WEETH_VAULT, WEETH_TREASURY, WEETH, "weETH vault", blk, 1, 10**21)

    print("\n## treasury async-exit surface (stETH treasury)")
    for sig in ("requestRedeem(uint256,address,address)", "redeemFromRequest(uint256,address,address)",
                "withdrawFromAssetManagementInternal(uint256)", "depositToAssetManagementInternal(uint256)",
                "ammAssetManagement()", "getLiquidityPoolBalance()"):
        r, err = call_raw(STETH_TREASURY, sel(sig) + "0" * 128, blk)
        msg = "OK" if not err else err[:70]
        print(f"   {sig:52s} -> {msg}")

    print("\n## idle stock at recent blocks (is the wall replenished?)")
    for back in (0, 5, 20, 60, 120, 200, 500):
        b = hex(head - back)
        try:
            i1 = u(STETH, "balanceOf(address)", [enc_addr(STETH_VAULT)], b)
            m1 = u(STETH_VAULT, "maxWithdraw(address)", [enc_addr(STETH_TREASURY)], b)
            t1 = u(STETH_VAULT, "totalAssets()", [], b)
            print(f"   block {head-back:>9}: idle={i1} maxWithdraw={m1} totalAssets={t1}")
        except Exception as e:
            print(f"   block {head-back:>9}: unavailable ({str(e)[:60]})")


if __name__ == "__main__":
    main()
