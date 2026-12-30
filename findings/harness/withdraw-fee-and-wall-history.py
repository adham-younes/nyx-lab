#!/usr/bin/env python3
"""S98 / s71: is the stETH exit wall's fee a parameter, and is the USDC wall stable?

Two history scans over eth_call at fixed pins (read-only, no transaction):

  A. stETH WithdrawManager.getWithdrawFee() at sampled pins, then a bisection for
     each value change, then the block's transactions filtered to the manager -
     the fee is set by `updateWithdrawFee(uint256)` (selector 0xdaf635de).

  B. USDC AM vault: maxWithdraw(treasury) vs `withdraw(maxWithdraw)` at sampled
     pins.  A revert means the vault can pay only its idle balance at that block
     (the M-343 wall); OK means it pulled the rest out of its markets.

usage: python3 withdraw-fee-and-wall-history.py [from_block] [to_block] [step]
"""
import importlib.util
import os
import sys

_here = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("nav", os.path.join(_here, "pools-am-nav-probe.py"))
nav = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(nav)

sel, call, as_int, word, addr_word = nav.sel, nav.call, nav.as_int, nav.word, nav.addr_word
nav.RPC = os.environ.get("RPC", "https://eth.drpc.org")

MGR = "0xad88f84c152f9a65f71472235f9e8f3f63abee79"          # stETH AM WithdrawManager
USDC_VAULT = "0x43ee0243ea8cf02f7087d8b16c8d2007cc9c7ca2"
USDC_TREASURY = "0x137000352b4ed784e8fa8815d225c713ab2e7dc9"
USDC = "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48"


def fee(block):
    return as_int(call(MGR, sel("getWithdrawFee()"), block))


def try_withdraw(block, amount):
    try:
        nav.rpc("eth_call", [{"from": USDC_TREASURY, "to": USDC_VAULT,
                              "data": sel("withdraw(uint256,address,address)") + word(amount) +
                                      addr_word(USDC_TREASURY) + addr_word(USDC_TREASURY)},
                             hex(block)])
        return "OK"
    except RuntimeError as e:
        return "REVERT " + str(e)[:120]


def main():
    head = int(nav.rpc("eth_blockNumber", []), 16)
    lo = int(sys.argv[1]) if len(sys.argv) > 1 else 26733967
    hi = int(sys.argv[2]) if len(sys.argv) > 2 else head
    step = int(sys.argv[3]) if len(sys.argv) > 3 else 600
    print(f"# fee/wall history {lo}..{hi} step {step} rpc={nav.RPC}")

    print("\n## A. stETH WithdrawManager.getWithdrawFee()")
    seen = []
    b = lo
    while b <= hi:
        f = fee(b)
        seen.append((b, f))
        print(f"   {b}  {f}")
        b += step
    changes = [seen[i] for i in range(1, len(seen)) if seen[i][1] != seen[i - 1][1]]
    for blk, new in changes:
        # bisect the exact first block holding `new` between the last sample and this one
        a = max(lo, blk - step)
        prev = fee(a)
        while blk - a > 1:
            m = (a + blk) // 2
            if fee(m) == new:
                blk = m
            else:
                a = m
        blk_obj = nav.rpc("eth_getBlockByNumber", [hex(blk), True])
        print(f"   CHANGE: fee {prev} -> {new} at block {blk} ts {int(blk_obj['timestamp'], 16)}")
        for tx in blk_obj["transactions"]:
            if (tx.get("to") or "").lower() == MGR.lower():
                print(f"      tx {tx['hash']} from {tx['from']} selector {tx['input'][:10]} "
                      f"arg {int(tx['input'][10:], 16) if len(tx['input']) > 10 else 0}")

    print("\n## B. USDC AM vault: withdraw(maxWithdraw(treasury)) at sampled pins")
    b = lo
    while b <= hi:
        mw = as_int(call(USDC_VAULT, sel("maxWithdraw(address)") + addr_word(USDC_TREASURY), b))
        idle = as_int(call(USDC, sel("balanceOf(address)") + addr_word(USDC_VAULT), b))
        print(f"   {b}  maxWithdraw={mw}  idle={idle}  withdraw(maxWithdraw) -> {try_withdraw(b, mw)}")
        b += step


if __name__ == "__main__":
    main()
