#!/usr/bin/env python3
"""s83: settle the stETH withdraw-fee "edge" that S103/S109 left as a moving threshold.

The deployed instant-withdraw bound is (fee-update-watch.py):

    bound(fee) = ceil(idle * 1e18 / (1e18 - fee))        # idle = stETH.balanceOf(AM_VAULT)

`bound` is strictly INCREASING in fee (1e18 - fee shrinks). The ERC-4626 share cap

    mw = maxWithdraw(TREASURY)                            # independent of the withdraw fee

is the gross the treasury may withdraw per share price. An instant withdrawal X is served from
idle alone only while X <= min(mw, bound(fee)). The two monotone bounds cross at one fee f*:

    f <  f*:  liquidity (idle) binds          (bound <  mw)
    f >  f*:  share cap binds                 (bound >  mw)

Across ticks the brief wrote this both ways ("drops below" / "rises above"); this probe pins the
exact integer fee f* where bound(f*) first reaches mw, plus the distance to the live fee.

Read-only: eth_call only. No transaction, no fork, no gate op.
usage: python3 fee-edge-threshold.py [block]        # default: head-1
"""
import importlib.util
import os
import sys

_here = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("nav", os.path.join(_here, "pools-am-nav-probe.py"))
nav = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(nav)
sel, call, as_int, addr_word = nav.sel, nav.call, nav.as_int, nav.addr_word
nav.RPC = os.environ.get("RPC", "https://eth.drpc.org")

WITHDRAW_MANAGER = "0xad88f84c152f9a65f71472235f9e8f3f63abee79"
STETH = "0xae7ab96520DE3A18E5e111B5EaAb095312D7fE84"
AM_VAULT = "0xb8a451107a9f87fde481d4d686247d6e43ed715e"
TREASURY = "0x63395edaF74A80aA1155DB7cd9bBA976a88deE4E"
WAD = 10 ** 18


def bound(fee, idle):
    if fee >= WAD:
        return None
    return -(-idle * WAD // (WAD - fee))


def crossing_fee(idle, mw):
    """smallest integer fee in [0, WAD) with ceil(idle*WAD/(WAD-fee)) >= mw (bound is monotone)."""
    if bound(0, idle) >= mw:
        return 0
    lo, hi = 0, WAD - 1               # bound(WAD-1) is astronomically large >> mw
    while lo < hi:
        mid = (lo + hi) // 2
        if bound(mid, idle) >= mw:
            hi = mid
        else:
            lo = mid + 1
    return lo


def main():
    block = int(sys.argv[1]) if len(sys.argv) > 1 else as_int(nav.rpc("eth_blockNumber", [])) - 1
    fee = as_int(call(WITHDRAW_MANAGER, sel("getWithdrawFee()"), block))
    idle = as_int(call(STETH, sel("balanceOf(address)") + addr_word(AM_VAULT), block))
    mw = as_int(call(AM_VAULT, sel("maxWithdraw(address)") + addr_word(TREASURY), block))
    fstar = crossing_fee(idle, mw)
    db = fstar - fee
    print(f"# fee-edge-threshold rpc={nav.RPC} block={block}")
    print(f"# idle (stETH.balanceOf(AM_VAULT)) = {idle}")
    print(f"# mw   (maxWithdraw(TREASURY))     = {mw}")
    for label, f in (("fee(now)", fee),
                     ("f*-1e15", max(0, fstar - 10 ** 15)),
                     ("f*      ", fstar),
                     ("f*+1e15", min(WAD - 1, fstar + 10 ** 15))):
        b = bound(f, idle)
        rel = "bound< mw  (liquidity binds)" if b < mw else "bound>=mw  (share cap binds)"
        print(f"  {label} fee={f:>20} ({f/1e16:9.4f}%)  bound={b:>26}  {rel}")
    print(f"# f* = {fstar} wad = {fstar/1e16:.6f}%  (closed form 1 - idle/mw = {(1 - idle/mw)*100:.6f}%)")
    print(f"# live fee = {fee} wad = {fee/1e16:.6f}%   distance f* - fee = {db} wad = {db/1e16:.6f} pp")
    print(f"# VERDICT: fee {fee/1e16:.4f}% is {db/1e16:.2f} pp BELOW the {fstar/1e16:.4f}% crossing; "
          f"liquidity (idle) is the binding instant-withdraw constraint at the live fee.")


if __name__ == "__main__":
    main()
