#!/usr/bin/env python3
"""S99 / s72: date the USDC vault's instant-liquidity flip to an exact block.

S98/M-357: `withdraw(maxWithdraw(treasury))` from the treasury REVERTs at 26,738,700 and
26,739,300 but succeeds at 26,739,438, while idle barely moves => the binding term is the
third-party market liquidity behind the fuses, not a vault parameter.

This probe bisects on BLOCK NUMBER (not amount) for the transition, so the oscillation is
dated to one block instead of bracketed by samples.  Read-only: eth_call only.
usage: python3 usdc-wall-flip-bisect.py [lo_block] [hi_block]
"""
import importlib.util
import os
import sys

_here = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("nav", os.path.join(_here, "pools-am-nav-probe.py"))
nav = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(nav)

sel, call, as_int, word, addr_word = nav.sel, nav.call, nav.as_int, nav.word, nav.addr_word
RPC = os.environ.get("RPC", "https://eth.drpc.org")
nav.RPC = RPC

AM_VAULT = "0x43ee0243ea8cf02f7087d8b16c8d2007cc9c7ca2"
TREASURY = "0x137000352B4ed784e8fa8815d225c713AB2e7Dc9"
USDC = "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48"


def state(block):
    idle = as_int(call(USDC, sel("balanceOf(address)") + addr_word(AM_VAULT), block))
    mw = as_int(call(AM_VAULT, sel("maxWithdraw(address)") + addr_word(TREASURY), block))
    try:
        nav.rpc("eth_call", [{"to": AM_VAULT, "from": TREASURY,
                              "data": sel("withdraw(uint256,address,address)") + word(mw)
                                      + addr_word(TREASURY) + addr_word(TREASURY)}, hex(block)])
        ok, err = True, None
    except RuntimeError as e:
        ok, err = False, str(e)[:90]
    return idle, mw, ok, err


def main():
    lo = int(sys.argv[1]) if len(sys.argv) > 1 else 26_739_300
    hi = int(sys.argv[2]) if len(sys.argv) > 2 else 26_739_438
    i_lo, m_lo, ok_lo, e_lo = state(lo)
    i_hi, m_hi, ok_hi, e_hi = state(hi)
    print(f"# usdc-wall-flip-bisect rpc={RPC}")
    print(f"lo {lo}: idle={i_lo} maxWithdraw={m_lo} pay={ok_lo} {e_lo or ''}")
    print(f"hi {hi}: idle={i_hi} maxWithdraw={m_hi} pay={ok_hi} {e_hi or ''}")
    if ok_lo == ok_hi:
        print(f"NO TRANSITION in [{lo},{hi}] (both pay={ok_lo}) - widen the bracket")
        return
    while hi - lo > 1:
        mid = (lo + hi) // 2
        _, _, ok, _ = state(mid)
        if ok == ok_hi:
            hi = mid
        else:
            lo = mid
    i_b, m_b, ok_b, e_b = state(hi)
    print(f"FLIP: last block with pay={not ok_b} = {hi - 1}; first block with pay={ok_b} = {hi}")
    print(f"      at {hi}: idle={i_b} maxWithdraw={m_b} bound={m_b if ok_b else 'n/a'}")
    print(f"      idle move across the flip = {i_b - i_lo} wei")


if __name__ == "__main__":
    main()
