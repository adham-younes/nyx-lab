#!/usr/bin/env python3
"""S33: weETH pools-service static closure + router-residue / donation-surface control (read-only).

Read-only: eth_call / eth_getCode / eth_getBalance only. No transaction, no fork, no gate op.

Purpose:
  (1) Router residue control - what value does the in-scope router actually hold right now?
      The M-024/M-025 "whole-claim credit" (getTotalEtherClaimOf(router)) and M-029 "whole-balance
      credit" surfaces are only exploitable if a NON-donor can strand value on the router. This pins
      the current residue to wei.
  (2) weETH redeem liveness - confirm `redeemFromAmmPoolWeEth` is routed and alive (burns msg.sender
      ipweETH, pays weETH from treasury) so we prove the path exists without holding a token.
  (3) eETH claim control - the whole-claim credit reads getTotalEtherClaimOf(router), not a delta.

usage: python3 weeth-service-closure-pin.py [block]
"""
import importlib.util
import os
import sys

_here = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("nav", os.path.join(_here, "pools-am-nav-probe.py"))
nav = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(nav)
sel, rpc, addr_word, as_int = nav.sel, nav.rpc, nav.addr_word, nav.as_int

ROUTER = "0x16d104009964e694761C0bf09d7Be49B7E3C26fd"
WEETH_SERVICE = "0x6966defb920d4d0aa8886feddc7f84e1b1c5a318"
STETH = "0xae7ab96520de3a18e5e111b5eaab095312d7fe84"
WEETH = "0xCd5fE23C85820F7B72D0926FC9b05b43E359b7ee"
WETH = "0xc02aaa39b223fe8d0a0e5c4f27ead9083c756cc2"
EETH = "0x35fA164735182de50811E8e2E824cFb9B6118ac2"
EETH_POOL = "0x308861A430be4cce5502d0A12724771Fc6DaF216"


def main():
    block = int(sys.argv[1]) if len(sys.argv) > 1 else int(rpc("eth_blockNumber", []), 16)
    print(f"# block={block} rpc={nav.RPC}")
    print(f"# weeth_service code bytes = {len(rpc('eth_getCode', [WEETH_SERVICE, hex(block)]))//2 - 1}")

    print("\n## router residue (what an attacker could capture / a donor must create)")
    print(f"   ETH   balanceOf(router) = {int(rpc('eth_getBalance', [ROUTER, hex(block)]), 16)} wei")
    for name, tok in (("stETH", STETH), ("weETH", WEETH), ("WETH", WETH), ("eETH", EETH)):
        r = as_int(rpc("eth_call", [{"to": tok, "data": sel("balanceOf(address)") + addr_word(ROUTER)}, hex(block)]))
        print(f"   {name:6s} balanceOf(router) = {r}")

    print("\n## ether.fi whole-claim credit (the M-024 surface reads this, NOT a delta)")
    try:
        claim = as_int(rpc("eth_call", [{"to": EETH_POOL, "data": sel("getTotalEtherClaimOf(address)") + addr_word(ROUTER)}, hex(block)]))
        print(f"   getTotalEtherClaimOf(router) = {claim}")
    except Exception as e:
        print(f"   getTotalEtherClaimOf(router) -> ERR {e}")

    print("\n## weETH redeem liveness (EOA holds 0 ipweETH -> expect a burns-check revert, not empty)")
    try:
        r = rpc("eth_call", [{"from": "0x00000000000000000000000000000000deadbeef",
                              "to": ROUTER,
                              "data": sel("redeemFromAmmPoolWeEth(address,uint256)") + addr_word("0x00000000000000000000000000000000deadbeef") + hex(1)[2:].rjust(64, "0")},
                             hex(block)])
        print(f"   redeemFromAmmPoolWeEth -> OK? {r}")
    except Exception as e:
        print(f"   redeemFromAmmPoolWeEth -> {e}")


if __name__ == "__main__":
    main()
