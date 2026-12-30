#!/usr/bin/env python3
"""S99 / s72: does the stETH AM-vault instant-withdraw bound track the withdraw fee 1:1?

S94/M-339: bound = ceil(idle * 1e18 / (1e18 - fee)) with `withdraw` from=treasury.
M-356: the fee is operator-set and moved twice.  This probe re-measures the bound by
width-1 bisection at pins spanning THREE distinct fee values and prints the residual
against the fee model at each pin.  residual == 0 at every pin => idle and fee are the
only terms; any non-zero residual is a second term and a new line of enquiry.

Read-only: eth_call only.  No transaction, no fork.
usage: python3 steth-wall-fee-drift.py [block ...]
"""
import importlib.util
import os
import sys

_here = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("nav", os.path.join(_here, "pools-am-nav-probe.py"))
nav = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(nav)

sel, call, words, as_int, word, addr_word = (
    nav.sel, nav.call, nav.words, nav.as_int, nav.word, nav.addr_word)

RPC = os.environ.get("RPC", "https://eth.drpc.org")
nav.RPC = RPC

STETH = "0xae7ab96520DE3A18E5e111B5EaAb095312D7fE84"
AM_VAULT = "0xb8a451107a9f87fde481d4d686247d6e43ed715e"
TREASURY = "0x63395edaF74A80aA1155DB7cd9bBA976a88deE4E"
WITHDRAW_MANAGER = "0xad88f84c152f9a65f71472235f9e8f3f63abee79"

DEFAULT_PINS = (26_736_000, 26_737_500, 26_739_510)


def try_int(to, data, block, frm=None):
    p = {"to": to, "data": data}
    if frm:
        p["from"] = frm
    try:
        return nav.rpc("eth_call", [p, hex(block)]), None
    except RuntimeError as e:
        return None, str(e)[:120]


def withdraw_ok(amount, block):
    _, err = try_int(AM_VAULT, sel("withdraw(uint256,address,address)") + word(amount)
                     + addr_word(TREASURY) + addr_word(TREASURY), block, TREASURY)
    return err is None


def bound_at(block, hi):
    if withdraw_ok(hi, block):
        return None
    lo, steps = 1, 0
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if withdraw_ok(mid, block):
            lo = mid
        else:
            hi = mid
        steps += 1
    return lo, hi, steps


def main():
    pins = [int(a) for a in sys.argv[1:]] or list(DEFAULT_PINS)
    print(f"# steth-wall-fee-drift rpc={RPC}")
    print(f"{'pin':>10} {'fee':>18} {'fee%':>12} {'idle':>24} {'maxWithdraw':>24} "
          f"{'bound':>24} {'ceil(idle/(1-fee))':>24} {'residual':>6} {'steps':>5}")
    for block in pins:
        fee = as_int(call(WITHDRAW_MANAGER, sel("getWithdrawFee()"), block))
        idle = as_int(call(STETH, sel("balanceOf(address)") + addr_word(AM_VAULT), block))
        mw = as_int(call(AM_VAULT, sel("maxWithdraw(address)") + addr_word(TREASURY), block))
        res = bound_at(block, mw if mw > 0 else 1)
        model = -(-idle * 10 ** 18 // (10 ** 18 - fee))
        if res is None:
            print(f"{block:>10} {fee:>18} {fee / 1e16:>12.9f} {idle:>24} {mw:>24} "
                  f"{'NO WALL (bound=maxWithdraw)':>24} {model:>24} {'n/a':>6} {'-':>5}")
            continue
        bound, first_bad, steps = res
        print(f"{block:>10} {fee:>18} {fee / 1e16:>12.9f} {idle:>24} {mw:>24} "
              f"{bound:>24} {model:>24} {bound - model:>6} {steps:>5}  first_bad={first_bad}")


if __name__ == "__main__":
    main()
