#!/usr/bin/env python3
"""S113: invariant watch on the weETH AmmStorage bucket-region word window.

Read-only: eth_getStorageAt only. No transaction, no fork, no gate op.

Claim under watch (M-404): the subtracted terms of
    AmmTreasuryBaseV2.getLiquidityPoolBalance() = float + maxWithdraw - collatPF - collatRF
                                                  - iporPublicationFee - treasuryBucket - liqDeposits
are written only by the open/close-swap paths, and the deployed router exposes NO weETH swap
selector => the bucket words must stay zero and the weETH freeze margin must stay == the whole float.

The window 190..220 brackets the stETH build's measured bucket words (collatWord=202,
bucketsWord=203, S32). The weETH storage is a different impl, so the window is deliberately wider
than the known pair and the check is "all zero", which holds for any layout inside the window.

usage: RPC=https://eth.drpc.org PINS=26700000,26720000,26741000 python3 weeth-bucket-word-watch.py
"""
import importlib.util
import os

_here = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("nav", os.path.join(_here, "pools-am-nav-probe.py"))
nav = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(nav)

STORAGE = "0x77Fe3a8E8d1d73Df54Ca07674Bf1bD6C5841e3b5"  # weETH AmmStorage proxy
SLOTS = list(range(190, 221))


def main():
    pins = [int(x) for x in os.environ.get("PINS", "").split(",") if x] or [int(nav.rpc("eth_blockNumber", []), 16)]
    print(f"# rpc={nav.RPC} weETH storage={STORAGE} slots {SLOTS[0]}..{SLOTS[-1]}")
    for pin in pins:
        vals = {s: nav.rpc("eth_getStorageAt", [STORAGE, hex(s), hex(pin)]) for s in SLOTS}
        nz = [(s, vals[s]) for s in SLOTS if vals[s] and int(vals[s], 16)]
        print(f"PIN {pin} ({hex(pin)}) nonzero -> {nz if nz else f'NONE (all {len(SLOTS)} words zero)'}")


if __name__ == "__main__":
    main()
