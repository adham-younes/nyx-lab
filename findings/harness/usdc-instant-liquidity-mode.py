#!/usr/bin/env python3
"""s114: which bound closes the USDC AM vault's withdraw at a pin - idle balance or the share cap?

fee-edge-four-pool.py reports `X_obs` (largest non-reverting withdraw) and a `why` string. Two modes
were observed on the USDC lane:

  WALL-CLOSED  withdraw(mw) reverts `ERC20: transfer amount exceeds balance`  => idle binds, X_obs ~ idle
  mw-payable   withdraw(mw) succeeds                                          => share cap binds

This probe prints, per pin, the terms needed to tell the two apart plus the vault's own accounting, so a
mode flip can be dated to a block and shaped (drift vs step, rules 139/143/144).

  idle      USDC.balanceOf(AM)              the vault's instant USDC
  mw        AM.maxWithdraw(treasury)        ERC-4626 share cap
  nav       AM.convertToAssets(shares)      NAV of the treasury position
  model     ceil(idle*1e18/(1e18-fee))      S94/M-339 liquidity bound
  ok(mw)    eth_call withdraw(mw,treasury,treasury) from=treasury
  ok(model) eth_call withdraw(model,...)    (the fee-model prediction, when model < mw)

Read-only: eth_call only. No transaction, no fork, no gate op.
usage: RPC=https://eth.drpc.org python3 usdc-instant-liquidity-mode.py [block ...]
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

WITHDRAW_MANAGER = "0xad88f84c152f9a65f71472235f9e8f3f63abee79"
USDC = "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48"
AM = "0x43Ee0243eA8CF02f7087d8B16C8D2007CC9c7cA2"
TREASURY = "0x137000352B4ed784e8fa8815d225c713AB2e7Dc9"
WAD = 10 ** 18
WITHDRAW_SEL = sel("withdraw(uint256,address,address)")


def can_withdraw(amount, block):
    data = WITHDRAW_SEL + word(amount) + addr_word(TREASURY) + addr_word(TREASURY)
    try:
        nav.rpc("eth_call", [{"from": TREASURY, "to": AM, "data": data}, hex(block)])
        return True, ""
    except RuntimeError as e:
        return False, str(e)[:90]


def probe(block):
    fee = as_int(call(WITHDRAW_MANAGER, sel("getWithdrawFee()"), block))
    idle = as_int(call(USDC, sel("balanceOf(address)") + addr_word(AM), block))
    mw = as_int(call(AM, sel("maxWithdraw(address)") + addr_word(TREASURY), block))
    shares = as_int(call(AM, sel("balanceOf(address)") + addr_word(TREASURY), block))
    supply = as_int(call(AM, sel("totalSupply()"), block))
    ta = as_int(call(AM, sel("totalAssets()"), block))
    nav_v = as_int(call(AM, sel("convertToAssets(uint256)") + word(shares), block))
    model = -(-idle * WAD // (WAD - fee)) if fee < WAD else None
    ok_mw, err_mw = can_withdraw(mw, block) if mw else (True, "")
    ok_model, err_model = can_withdraw(model, block) if model and model < mw else (None, "")
    mode = "mw-payable" if ok_mw else "WALL-CLOSED"
    ts = int(nav.rpc("eth_getBlockByNumber", [hex(block), False])["timestamp"], 16)
    print(f"{block} ts={ts} fee={fee} idle={idle} mw={mw} nav={nav_v} shares={shares} "
          f"supply={supply} totalAssets={ta} model={model} ok(mw)={int(ok_mw)} "
          f"ok(model)={'NA' if ok_model is None else int(ok_model)} mode={mode}"
          + (f" err(mw)={err_mw}" if err_mw else ""))
    return mode


def main():
    blocks = [int(a) for a in sys.argv[1:]]
    if not blocks:
        blocks = [as_int(nav.rpc("eth_blockNumber", []), 16) - 1]
    for b in blocks:
        probe(b)


if __name__ == "__main__":
    main()
