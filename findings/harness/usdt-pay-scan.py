#!/usr/bin/env python3
"""S101 / s74: is the USDT vault a WALL, or only a snapshot?  (M-357 class, queued item (b))

S99/M-360 found USDT paid its whole `maxWithdraw` at every pin tried (two pins, 72 blocks
apart).  S98/M-357 showed the USDC vault oscillates - it could NOT pay `maxWithdraw` at
some blocks and could at others.  This probe asks the same question of USDT over a wide
window, with a MOVING threshold (the vault's own `maxWithdraw` at that block), which is
exactly the question "has this vault ever failed to honour its own maxWithdraw?".

  scan mode  : at each pin, read maxWithdraw(treasury) AT THAT BLOCK, then call
               withdraw(mw, treasury, treasury) from=treasury at that block.  pay/no-pay
               plus idle and the maxWithdraw value.  step controls the resolution.
  cross mode : bisect on BLOCK NUMBER for the first block where withdraw(T) succeeds,
               T fixed.  Use to date a transition found by scan: a crossing at one block
               is a discrete market move (read that block's txns, method rule 55); a
               crossing where a linear model predicts is accrual (rule 57).

Read-only: eth_call only.  No transaction, no fork, no gate.
usage:
  python3 usdt-pay-scan.py scan  <VAULT> <lo> <hi> <step>
  python3 usdt-pay-scan.py pins  <VAULT> <block> [<block> ...]
  python3 usdt-pay-scan.py cross <VAULT> <lo> <hi> <threshold>
  python3 usdt-pay-scan.py ceiling <VAULT> <block>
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

# (vault, treasury, token) — same wiring as S98/S99.
VAULTS = {
    "USDC": ("0x43Ee0243eA8CF02f7087d8B16C8D2007CC9c7cA2",
             "0x137000352B4ed784e8fa8815d225c713AB2e7Dc9",
             "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48"),
    "USDT": ("0xAbAb980f0eCB232D52f422C6B68D25C3d0c18E3e",
             "0x28BC58e600eF718B9E97d294098abecb8c96b687",
             "0xdAC17F958D2ee523a2206206994597C13D831ec7"),
    "DAI":  ("0x20e934c725b6703f0ac696f1689008057db9ac44",
             "0xed7d74aa7eb1f12f83da36dfac1de2257b4e7523",
             "0x6B175474E89094C44Da98b954EedeAC495271d0F"),
    "stETH": ("0xb8a451107a9f87fde481d4d686247d6e43ed715e",
              "0x63395edaf74a80aa1155db7cd9bba976a88dee4e",
              "0xae7ab96520DE3A18E5e111B5EaAb095312D7fE84"),
}


def retry(fn, tries=6, delay=2.0):
    """drpc load-balances across nodes; a lagging node answers 'header not found'."""
    import time
    for i in range(tries):
        try:
            return fn()
        except RuntimeError as e:
            if i == tries - 1 or "header not found" not in str(e):
                raise
            time.sleep(delay * (i + 1))


def withdraw_ok(vault, treasury, amount, block):
    def go():
        nav.rpc("eth_call", [{"to": vault, "from": treasury,
                              "data": sel("withdraw(uint256,address,address)") + word(amount)
                                      + addr_word(treasury) + addr_word(treasury)}, hex(block)])
        return True
    try:
        return retry(go)
    except RuntimeError as e:
        if "header not found" in str(e):
            raise
        return False


def max_withdraw(vault, treasury, block):
    return as_int(retry(lambda: call(vault, sel("maxWithdraw(address)") + addr_word(treasury), block)))


def scan(name, lo, hi, step, pins=None):
    vault, treasury, token = VAULTS[name]
    print(f"# usdt-pay-scan scan vault={name} {vault} treasury={treasury} rpc={RPC}")
    if pins is None:
        print(f"# window [{lo},{hi}] step {step} (threshold = that block's own maxWithdraw)")
    else:
        print(f"# explicit pin list, {len(pins)} pins (threshold = that block's own maxWithdraw)")
    print(f"{'block':>10} {'idle':>22} {'maxWithdraw':>30} {'pay':>5}")
    fails = []
    todo = sorted(pins) if pins is not None else list(range(lo, hi + 1, step))
    for block in todo:
        mw = max_withdraw(vault, treasury, block)
        idle = as_int(retry(lambda: call(token, sel("balanceOf(address)") + addr_word(vault), block)))
        ok = withdraw_ok(vault, treasury, mw, block)
        print(f"{block:>10} {idle:>22} {mw:>30} {str(ok):>5}")
        if not ok:
            fails.append(block)
    print(f"# RESULT pins={len(todo)} fails={len(fails)}"
          + (f" first_fail={fails[0]} last_fail={fails[-1]} blocks={fails}" if fails else ""))


def cross(name, lo, hi, threshold):
    vault, treasury, token = VAULTS[name]
    ok_lo = withdraw_ok(vault, treasury, threshold, lo)
    ok_hi = withdraw_ok(vault, treasury, threshold, hi)
    print(f"# usdt-pay-scan cross vault={name} T={threshold} rpc={RPC}")
    print(f"lo {lo}: pay={ok_lo}   hi {hi}: pay={ok_hi}")
    if ok_lo == ok_hi:
        print(f"NO TRANSITION in [{lo},{hi}] (both pay={ok_lo})")
        return
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if withdraw_ok(vault, treasury, threshold, mid) == ok_hi:
            hi = mid
        else:
            lo = mid
    print(f"CROSSING: last block not-payable = {hi - 1}; first payable = {hi} (T={threshold})")


def ceiling(name, block):
    """Bisect the TRUE pay-ceiling and compare it to maxWithdraw: is maxWithdraw tight?"""
    vault, treasury, token = VAULTS[name]
    mw = max_withdraw(vault, treasury, block)
    hi = 4 * mw
    if withdraw_ok(vault, treasury, hi, block):
        print(f"{name} {block}: ceiling > 4*maxWithdraw - not bounded in range")
        return
    lo, steps = mw if withdraw_ok(vault, treasury, mw, block) else 0, 0
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if withdraw_ok(vault, treasury, mid, block):
            lo = mid
        else:
            hi = mid
        steps += 1
    print(f"{name} {block}: maxWithdraw={mw} true_ceiling={lo} slack={lo - mw} "
          f"(first_bad={hi}) steps={steps}")


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return
    mode = sys.argv[1]
    if mode == "scan" and len(sys.argv) >= 6:
        scan(sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5]))
    elif mode == "ceiling" and len(sys.argv) >= 4:
        ceiling(sys.argv[2], int(sys.argv[3]))
    elif mode == "pins" and len(sys.argv) >= 4:
        scan(sys.argv[2], 0, 0, 0, pins=[int(a) for a in sys.argv[3:]])
    elif mode == "cross" and len(sys.argv) >= 6:
        cross(sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5]))
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
