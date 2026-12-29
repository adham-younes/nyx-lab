#!/usr/bin/env python3
"""S94 / M-336..M-339: what IS the stETH exit-wall gap? (one command, read-only)

History: S90 refuted "gap = unrealised fee" by inequality; S92/M-329b decided the gap must be
"a real liquid stETH source held outside the vault"; S93/M-333 called it "a STATIC stock"
because it did not move over a zero-event window. All three are wrong. The gap is the
vault's WITHDRAW FEE: `withdraw(assets)` pays out `assets * (1 - fee)` and the stETH
transfer only has to fit in the vault's idle balance, so

    bound = ceil(idle * 1e18 / (1e18 - fee))

which is proportional to idle (so it moved byte-proportionally with a third-party redeem)
and needs no external liquidity at all.

This probe re-derives that identity from the chain in one block pin:

  A. instant-withdrawal fuse array (storage slot from PlasmaVaultStorageLib) -- length
  B. WithdrawManager address (storage slot) and getWithdrawFee()
  C. identity: ceil(idle*1e18/(1e18-fee)) vs the observed withdraw() bound
  D. control: stETH.transfer() from an empty account -- names the emitter of the revert
     string the exit wall returns, so "which contract refuses?" is measured, not assumed
  E. controls: idle == stETH.balanceOf(vault) == getPooledEthByShares(sharesOf(vault))

Read-only: eth_call / eth_getStorageAt / eth_blockNumber. No transaction, no fork.
usage: python3 fusion-withdraw-mechanism.py [block]
"""
import importlib.util
import os
import sys

_here = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location(
    "nav", os.path.join(_here, "pools-am-nav-probe.py"))
nav = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(nav)

rpc = nav.rpc
keccak256 = nav.keccak256

VAULT = "0xb8a451107a9f87fde481d4d686247d6e43ed715e"
TREASURY = "0x63395edaf74a80aa1155db7cd9bba976a88dee4e"
STETH = "0xae7ab96520de3a18e5e111b5eaab095312d7fe84"

# PlasmaVaultStorageLib (verified source, solc 0.8.26)
S_FUSES = 0xd243afa3da07e6bdec20fdd573a17f99411aa8a62ae64ca2c426d3a86ae0ac00
S_WITHDRAW_MANAGER = 0xb37e8684757599da669b8aea811ee2b3693b2582d2c730fab3f4965fa2ec3e11


def sel(sig):
    return "0x" + keccak256(sig.encode()).hex()[:8]


def enc_uint(x):
    return hex(int(x))[2:].rjust(64, "0")


def enc_addr(a):
    return a.lower()[2:].rjust(64, "0")


def call_raw(to, data, block, frm=None):
    p = {"to": to, "data": data}
    if frm:
        p["from"] = frm
    try:
        return rpc("eth_call", [p, block]), None
    except RuntimeError as e:
        return None, str(e)[:300]


def u(to, sig, args=(), block="latest", frm=None):
    r, err = call_raw(to, sel(sig) + "".join(args), block, frm)
    if err:
        return "ERR:" + err[:80]
    return int(r, 16) if r not in ("0x", "") else 0


def sto(addr, slot, block):
    return int(rpc("eth_getStorageAt", [addr, hex(int(slot)), block]), 16)


def withdraw_bound(vault, treasury, block, idle, fee):
    """bracket the bound to +-1 wei around the fee model, then confirm both verdicts."""
    model = -(-idle * 10 ** 18 // (10 ** 18 - fee))  # ceil
    lo_ok = call_raw(vault, sel("withdraw(uint256,address,address)") +
                     enc_uint(model) + enc_addr(treasury) + enc_addr(treasury), block, treasury)
    hi_ok = call_raw(vault, sel("withdraw(uint256,address,address)") +
                     enc_uint(model + 1) + enc_addr(treasury) + enc_addr(treasury), block, treasury)
    return model, lo_ok[1], hi_ok[1]


def main():
    arg = sys.argv[1] if len(sys.argv) > 1 else None
    bh = int(arg) if arg and arg != "latest" else int(rpc("eth_blockNumber", []), 16)
    block = hex(bh)
    print(f"# block={bh} ({block}) vault={VAULT}")

    idle = u(STETH, "balanceOf(address)", [enc_addr(VAULT)], block)
    shares = u(STETH, "sharesOf(address)", [enc_addr(VAULT)], block)
    pooled = u(STETH, "getPooledEthByShares(uint256)", [enc_uint(shares)], block)
    print("\n## E. controls")
    print(f"   idle stETH in vault      = {idle}")
    print(f"   sharesOf(vault)          = {shares}")
    print(f"   getPooledEthByShares(sh) = {pooled}  ({'MATCH' if pooled == idle else 'DIFF'})")

    print("\n## A. instant-withdrawal fuses (slot CFG_PLASMA_VAULT_INSTANT_WITHDRAWAL_FUSES_ARRAY)")
    n = sto(VAULT, S_FUSES, block)
    print(f"   fuse array length        = {n}")
    if n:
        base = int.from_bytes(keccak256(S_FUSES.to_bytes(32, "big")), "big")
        for i in range(n):
            w = sto(VAULT, base + i, block)
            print(f"   fuse[{i}] = 0x{hex(w)[2:].rjust(40, '0')[-40:]}")

    print("\n## B. withdraw manager (slot WITHDRAW_MANAGER)")
    wm = "0x" + hex(sto(VAULT, S_WITHDRAW_MANAGER, block))[2:].rjust(40, "0")[-40:]
    fee = u(wm, "getWithdrawFee()", (), block)
    rel = u(wm, "getSharesToRelease()", (), block)
    print(f"   withdrawManager          = {wm}")
    print(f"   getWithdrawFee()         = {fee}")
    print(f"   getSharesToRelease()     = {rel}")
    if not isinstance(fee, int) or not isinstance(idle, int):
        print("!! fee/idle unreadable, aborting")
        return 1

    print("\n## C. identity bound = ceil(idle*1e18/(1e18-fee))")
    model, e_lo, e_hi = withdraw_bound(VAULT, TREASURY, block, idle, fee)
    print(f"   model bound              = {model}")
    print(f"   withdraw(model)   -> {'OK' if not e_lo else 'REVERT ' + e_lo[:110]}")
    print(f"   withdraw(model+1) -> {'OK (model is not the bound)' if not e_hi else 'REVERT ' + e_hi[:110]}")
    print(f"   gap = model - idle       = {model - idle}")
    print(f"   gap/idle                 = {(model - idle) / idle:.20f}")
    print(f"   fee/(1e18-fee)           = {fee / (10 ** 18 - fee):.20f}   (must equal gap/idle)")

    print("\n## D. control: who emits the wall's revert string?")
    r, e = call_raw(STETH, sel("transfer(address,uint256)") + enc_addr(TREASURY) + enc_uint(10 ** 24),
                    block, "0x00000000000000000000000000000000deadbeef")
    print(f"   stETH.transfer(1e24) from empty account -> {'OK' if not e else e[:150]}")
    r, e = call_raw(STETH, sel("transfer(address,uint256)") + enc_addr(TREASURY) + enc_uint(1),
                    block, "0x00000000000000000000000000000000deadbeef")
    print(f"   stETH.transfer(1 wei) from empty account -> {'OK' if not e else e[:150]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
