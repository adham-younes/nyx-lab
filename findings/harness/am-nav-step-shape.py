#!/usr/bin/env python3
"""S137/s110: shape a lane's AM NAV across pins, so a step can be told from drift and then dated.

`maxWithdraw(treasury)` is the ceiling term inside the in-scope `AmmTreasuryBaseV2.getLiquidityPoolBalance()`
and it belongs to a third-party Fusion PlasmaVault, so it moves on that vault's schedule. A watch that
only compares pins cannot tell "the operator stepped the NAV in one block" from "the NAV drifted", and
the two have different consequences: a step is dateable to a tx and belongs in the record, drift is noise.

    python3 findings/harness/am-nav-step-shape.py <block> [<block> ...]

Prints one row per pin: maxWithdraw / totalAssets / totalSupply / balanceOf(treasury). Read-only eth_call.
Then bisect a suspected step on totalAssets (it is monotone over a short window) and scan the dated block
for the tx that touches the vault - two instruments, both eth_call/eth_getBlockByNumber.
"""
import importlib.util
import os
import sys

_here = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("nav", os.path.join(_here, "pools-am-nav-probe.py"))
nav = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(nav)
nav.RPC = os.environ.get("RPC", "https://eth.drpc.org")

call, sel, addr_word = nav.call, nav.sel, nav.addr_word

# stETH lane (S137); pass AM/treasury as argv[0]/argv[1] to reuse on another lane
AM = os.environ.get("AM_VAULT", "0xb8a451107a9f87fde481d4d686247d6e43ed715e")
T = os.environ.get("TREASURY", "0x63395EDAF74a80aa1155dB7Cd9BBA976a88DeE4E")


def main():
    blocks = [int(a) for a in sys.argv[1:]]
    if not blocks:
        print(__doc__)
        return 2
    print(f"# am-nav-step-shape rpc={nav.RPC} am={AM} treasury={T}")
    print(f"{'block':>10} {'maxWithdraw':>24} {'totalAssets':>24} {'totalSupply':>24} {'shares(treasury)':>24}")
    for b in blocks:
        mw = int(call(AM, sel("maxWithdraw(address)") + addr_word(T), b), 16)
        ta = int(call(AM, sel("totalAssets()"), b), 16)
        ts = int(call(AM, sel("totalSupply()"), b), 16)
        sh = int(call(AM, sel("balanceOf(address)") + addr_word(T), b), 16)
        print(f"{b:>10} {mw:>24} {ta:>24} {ts:>24} {sh:>24}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
