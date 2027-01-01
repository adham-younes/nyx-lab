#!/usr/bin/env python3
"""s123: what does the USDC lane's payability actually equal? Bisect it, do not model it.

fee-edge-four-pool.py reports `X_obs` = the largest non-reverting withdraw, by bisect.  This probe
bisects the same quantity and then DECOMPOSES it against the two terms that can source it:

    idle        USDC.balanceOf(vault)
    posA        floor(shares(vault, market A) * tsa_A / tss_A)   market A = the tx's exit leg
    posB        same for market B = the tx's enter leg

S123 measured, at the flip block 26,754,742, exactly
    max_payable = idle + posA = 11,269,791,595 + 1,259   (residual 0)
while posB held 153,979,733,990 - i.e. the vault's withdraw path reaches market A only, so a
position migrated to B is unreachable even though B's own idle is 23.4 M USDC.  This probe re-runs
that identity at any pin, so "payability == idle + posA" is a measurement, not a story.

Read-only: eth_call only. No transaction, no fork, no gate op.
usage: RPC=https://eth.drpc.org python3 findings/harness/usdc-payability-identity.py [block ...]
"""
import importlib.util
import os
import sys

_here = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("nav", os.path.join(_here, "pools-am-nav-probe.py"))
nav = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(nav)
sel, call, as_int, word, addr_word, words = nav.sel, nav.call, nav.as_int, nav.word, nav.addr_word, nav.words
nav.RPC = os.environ.get("RPC", "https://eth.drpc.org")

VAULT = "0x43Ee0243eA8CF02f7087d8B16C8D2007CC9c7cA2"
TREASURY = "0x137000352B4ed784e8fa8815d225c713AB2e7Dc9"
USDC = "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48"
MORPHO = "0xbbbbbbbbbb9cc5e90e3b3af64bdaf62c37eeffcb"
MARKET_A = "0x3a85e619751152991742810df6ec69ce473daef99e28a64ab2340d7b7ccfee49"
MARKET_B = "0x64d65c9a2d91c36d56fbc42d69e979335320169b3df63bf92789e2c8883fcc64"
MARKET_C = "0xb323495f7e4148be5643a4ea4a8221eef163e4bccfdedc2a6f4696baacbc86cc"  # s124: third venue, from the 26,755,287 receipt


def payable(amount, block):
    data = sel("withdraw(uint256,address,address)") + word(amount) + addr_word(TREASURY) + addr_word(TREASURY)
    try:
        nav.rpc("eth_call", [{"from": TREASURY, "to": VAULT, "data": data}, hex(block)])
        return True
    except RuntimeError:
        return False


def pos_assets(mid, block):
    m = words(call(MORPHO, sel("market(bytes32)") + mid[2:], block))
    tsa, tss = int(m[0], 16), int(m[1], 16)
    p = words(call(MORPHO, sel("position(bytes32,address)") + mid[2:] + addr_word(VAULT), block))
    ps = int(p[0], 16)
    return (ps * tsa // tss if tss else 0), ps


def probe(block):
    idle = as_int(call(USDC, sel("balanceOf(address)") + addr_word(VAULT), block))
    mw = as_int(call(VAULT, sel("maxWithdraw(address)") + addr_word(TREASURY), block))
    pa, sa = pos_assets(MARKET_A, block)
    pb, sb = pos_assets(MARKET_B, block)
    pc, sc = pos_assets(MARKET_C, block)
    if not payable(mw, block):
        lo, hi = 0, mw                     # lo payable (0), hi reverts
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if payable(mid, block):
                lo = mid
            else:
                hi = mid
        mx = lo
    else:
        mx = mw
    print(f"{block} idle={idle:,} mw={mw:,} posA={pa:,} posB={pb:,} posC={pc:,} sharesA={sa:,} sharesB={sb:,} sharesC={sc:,}")
    print(f"    max_payable={mx:,} max_payable-idle={mx - idle:+,} "
          f"max_payable-(idle+posA)={mx - idle - pa:+,} max_payable-(idle+posA+posB)={mx - idle - pa - pb:+,} "
          f"max_payable-(idle+posA+posB+posC)={mx - idle - pa - pb - pc:+,} mw-max_payable={mw - mx:+,}")


def main():
    pins = [int(a) for a in sys.argv[1:]] or [as_int(nav.rpc("eth_blockNumber", []), 16) - 1]
    print(f"# usdc-payability-identity pins={pins} rpc={nav.RPC} vault={VAULT}")
    for b in pins:
        probe(b)


if __name__ == "__main__":
    main()
