#!/usr/bin/env python3
"""S103 / s76: the stETH withdraw fee is operator-settable - watch it and date any step.

M-356 read `getWithdrawFee()` as constant since 2026-12-29 and M-361 made the instant-withdraw
bound `ceil(idle / (1 - fee))`. A fee step moves that bound, so the fee is not a constant of the
deployment. This probe:

  * prints fee / idle / maxWithdraw / model bound at a list of pins;
  * bisects the first block between two pins where the fee differs;
  * lists the transactions to the withdraw manager in that block and decodes them.

Read-only: eth_call / eth_getBlockByNumber / eth_getTransactionReceipt only.

usage: python3 fee-update-watch.py                     # head + the S103 pins
       python3 fee-update-watch.py --pins 26739817,26739935
       python3 fee-update-watch.py --bisect 26739817 26739935
"""
import importlib.util
import json
import os
import sys

_here = os.path.dirname(os.path.abspath(__file__))


def _load(name):
    spec = importlib.util.spec_from_file_location(name.replace("-", "_").replace(".py", ""),
                                                  os.path.join(_here, name))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


nav = _load("pools-am-nav-probe.py")
sel, call, as_int, addr_word = nav.sel, nav.call, nav.as_int, nav.addr_word
RPC = os.environ.get("RPC", "https://eth.drpc.org")
nav.RPC = RPC

WITHDRAW_MANAGER = "0xad88f84c152f9a65f71472235f9e8f3f63abee79"
STETH = "0xae7ab96520DE3A18E5e111B5EaAb095312D7fE84"
AM_VAULT = "0xb8a451107a9f87fde481d4d686247d6e43ed715e"
TREASURY = "0x63395edaF74A80aA1155DB7cd9bBA976a88deE4E"

CANDIDATE_SIGS = ("updateWithdrawFee(uint256)", "setWithdrawFee(uint256)", "updateWithdrawFee()",
                  "withdrawFee()", "getWithdrawFee()", "updateFee()")


def fee_at(block):
    return as_int(call(WITHDRAW_MANAGER, sel("getWithdrawFee()"), block))


def pin(block):
    fee = fee_at(block)
    idle = as_int(call(STETH, sel("balanceOf(address)") + addr_word(AM_VAULT), block))
    mw = as_int(call(AM_VAULT, sel("maxWithdraw(address)") + addr_word(TREASURY), block))
    bound = -(-idle * 10 ** 18 // (10 ** 18 - fee)) if fee < 10 ** 18 else None
    print(f"{block:>10} {fee:>18} {fee / 1e16:>12.6f} {idle:>24} {mw:>24} {bound:>24}")


def resolve(selector):
    for sig in CANDIDATE_SIGS:
        if sel(sig) == selector:
            return sig
    return "UNKNOWN"


def bisect(lo, hi):
    f_lo = fee_at(lo)
    print(f"# bisect [{lo}, {hi}] fee(lo)={f_lo} fee(hi)={fee_at(hi)}")
    if f_lo == fee_at(hi):
        print("  no step in range")
        return
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if fee_at(mid) == f_lo:
            lo = mid
        else:
            hi = mid
    print(f"  first_changed_block={hi} fee_before={fee_at(hi - 1)} fee_after={fee_at(hi)}")
    block = nav.rpc("eth_getBlockByNumber", [hex(hi), True])
    print(f"  block_ts={int(block['timestamp'], 16)} txs={len(block['transactions'])}")
    for tx in block["transactions"]:
        if (tx.get("to") or "").lower() != WITHDRAW_MANAGER:
            continue
        data = tx.get("input") or ""
        print(f"  tx={tx['hash']} from={tx['from']} sig={resolve(data[:10])} input={data}")
        rc = nav.rpc("eth_getTransactionReceipt", [tx["hash"]])
        print(f"    status={rc.get('status')} logs={len(rc.get('logs', []))}")
        for lg in rc.get("logs", []):
            print(f"    log={lg['address']} topic0={lg['topics'][0]} data={lg['data']}")


def main():
    args = sys.argv[1:]
    print(f"# fee-update-watch rpc={RPC} manager={WITHDRAW_MANAGER}")
    if "--bisect" in args:
        i = args.index("--bisect")
        bisect(int(args[i + 1]), int(args[i + 2]))
        return
    if "--pins" in args:
        pins = [int(p) for p in args[args.index("--pins") + 1].split(",")]
    else:
        pins = [26_739_817, 26_739_885, 26_739_935]
    print(f"{'pin':>10} {'fee':>18} {'fee%':>12} {'idle':>24} {'maxWithdraw':>24} {'bound':>24}")
    for block in pins:
        pin(block)
    head = as_int(nav.rpc("eth_blockNumber", [])) - 1
    pin(head)


if __name__ == "__main__":
    main()
