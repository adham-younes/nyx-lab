#!/usr/bin/env python3
"""S100 / s73: date the AM-vault instant-withdraw BOUND (not just pay/no-pay).

S99/M-360 found the DAI bound grew +166,843,058 wei over 72 blocks with `idle` bit-identical
=> the drift is market-side.  S99/M-362 showed a USDC pay/no-pay flip can be dated to one
block and its cause named from that block's txns.  This probe does the same for the BOUND:

  sample mode  : measure the bound (width-1 bisection of withdraw(amt,treasury,treasury) from
                 the treasury) at a list of block pins, print the per-interval delta and the
                 per-block rate.  A constant rate is accrual (INFERRED); one oversized
                 interval is a jump worth dating.
  cross mode   : bisect on BLOCK NUMBER for the first block where withdraw(T) succeeds, where
                 T is a fixed threshold between the bounds at two pins.  A crossing at the
                 midpoint block = smooth accrual; a crossing at one block = a discrete jump;
                 read that block's txns to name the cause (method rule 55, M-362).

Read-only: eth_call only.  No transaction, no fork, no gate.
usage:
  python3 bound-drift-dating.py sample <VAULT> <pin> [<pin> ...]
  python3 bound-drift-dating.py cross  <VAULT> <lo_pin> <hi_pin> <threshold>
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

# (vault, treasury, token, decimals) — same wiring as S98/S99.
VAULTS = {
    "USDC": ("0x43Ee0243eA8CF02f7087d8B16C8D2007CC9c7cA2",
             "0x137000352B4ed784e8fa8815d225c713AB2e7Dc9",
             "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48", 6),
    "USDT": ("0xAbAb980f0eCB232D52f422C6B68D25C3d0c18E3e",
             "0x28BC58e600eF718B9E97d294098abecb8c96b687",
             "0xdAC17F958D2ee523a2206206994597C13D831ec7", 6),
    "DAI":  ("0x20e934c725b6703f0ac696f1689008057db9ac44",
             "0xed7d74aa7eb1f12f83da36dfac1de2257b4e7523",
             "0x6B175474E89094C44Da98b954EedeAC495271d0F", 18),
    "stETH": ("0xb8a451107a9f87fde481d4d686247d6e43ed715e",
              "0x63395edaF74A80aA1155DB7cd9bBA976a88deE4E",
              "0xae7ab96520DE3A18E5e111B5EaAb095312D7fE84", 18),
}

DEFAULT_DAI_PINS = (26_737_600, 26_738_000, 26_738_400, 26_738_800, 26_739_200, 26_739_610)


def withdraw_ok(vault, treasury, amount, block):
    try:
        nav.rpc("eth_call", [{"to": vault, "from": treasury,
                              "data": sel("withdraw(uint256,address,address)") + word(amount)
                                      + addr_word(treasury) + addr_word(treasury)}, hex(block)])
        return True
    except RuntimeError:
        return False


def bound_at(vault, treasury, block, hi):
    """width-1 bisection: largest amt with withdraw(amt) OK in [0, hi]; hi must fail."""
    if withdraw_ok(vault, treasury, hi, block):
        return None, 0
    lo, steps = 0, 0
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if withdraw_ok(vault, treasury, mid, block):
            lo = mid
        else:
            hi = mid
        steps += 1
    return lo, steps


def sample(name, pins):
    vault, treasury, token, dec = VAULTS[name]
    print(f"# bound-drift-dating sample vault={name} {vault} treasury={treasury} rpc={RPC}")
    print(f"{'pin':>10} {'idle':>26} {'maxWithdraw':>26} {'bound':>26} {'delta':>16} {'wei/block':>12} {'steps':>5}")
    prev = None
    for block in pins:
        idle = as_int(call(token, sel("balanceOf(address)") + addr_word(vault), block))
        mw = as_int(call(vault, sel("maxWithdraw(address)") + addr_word(treasury), block))
        bound, steps = bound_at(vault, treasury, block, mw)
        if bound is None:
            print(f"{block:>10} {idle:>26} {mw:>26} {'NO WALL (pays maxWithdraw)':>26}")
            prev = None
            continue
        if prev is None:
            print(f"{block:>10} {idle:>26} {mw:>26} {bound:>26} {'-':>16} {'-':>12} {steps:>5}")
        else:
            db = bound - prev[1]
            dblk = block - prev[0]
            rate = db / dblk if dblk else 0
            print(f"{block:>10} {idle:>26} {mw:>26} {bound:>26} {db:>16} {rate:>12.1f} {steps:>5}")
        prev = (block, bound)


def cross(name, lo, hi, threshold):
    vault, treasury, token, dec = VAULTS[name]
    ok_lo = withdraw_ok(vault, treasury, threshold, lo)
    ok_hi = withdraw_ok(vault, treasury, threshold, hi)
    print(f"# bound-drift-dating cross vault={name} T={threshold} rpc={RPC}")
    print(f"lo {lo}: pay={ok_lo}   hi {hi}: pay={ok_hi}")
    if ok_lo == ok_hi:
        print(f"NO TRANSITION in [{lo},{hi}] (both pay={ok_lo}) - threshold outside the drift window")
        return
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if withdraw_ok(vault, treasury, threshold, mid) == ok_hi:
            hi = mid
        else:
            lo = mid
    print(f"CROSSING: last block not-payable = {hi - 1}; first payable = {hi} "
          f"(T={threshold})")


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return
    mode = sys.argv[1]
    if mode == "sample":
        name = sys.argv[2] if len(sys.argv) > 2 else "DAI"
        pins = [int(a) for a in sys.argv[3:]] or list(DEFAULT_DAI_PINS)
        sample(name, pins)
    elif mode == "cross":
        name, lo, hi, thr = sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5])
        cross(name, lo, hi, thr)
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
