#!/usr/bin/env python3
"""S125 / s98: is the 0.30 %/yr per-block fee drag (S124/M-442, stETH vault only) a
Fusion-PlasmaVault property or a stETH-leg property?

S124/M-442 measured, on the stETH AM vault only, that on seven consecutive NON-rebase
blocks `totalAssets` falls by a constant 2,291,103,532,368 wei/block with totalSupply
constant, i.e. 0.3000258 %/yr. One vault is not a family: the drag could be a vault-level
management fee (then every IPOR AM vault shows it) or an artefact of the stETH leg
(then the other vaults do not).

Method (rule 111: sample the shape, never divide over a discrete event):
  for each vault, read totalAssets() and totalSupply() at N consecutive pins;
  print every delta; classify CONSTANT (one distinct delta) vs STEPPED (>=2);
  flag SUPPLY_MOVED if totalSupply changes inside the window (a discrete event);
  annualise only the CONSTANT case, at 7,200 blocks/day x 365.

The stETH vault is the POSITIVE CONTROL: it must reproduce -2,291,103,532,368 wei/block.

Read-only: eth_call only. No transaction, no fork.
usage: python3 am-vault-fee-drag.py [head_block] [--n 8]
"""
import importlib.util
import os
import sys

_here = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("nav", os.path.join(_here, "pools-am-nav-probe.py"))
nav = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(nav)

rpc, call, sel, as_int = nav.rpc, nav.call, nav.sel, nav.as_int

SEL_TA = sel("totalAssets()")
SEL_TS = sel("totalSupply()")

# (name, vault, note)  stETH first = positive control for M-442
VAULTS = [
    ("stETH", "0xB8a451107A9f87FDe481D4D686247D6e43Ed715e", "CONTROL (M-442: -2291103532368/blk)"),
    ("USDC",  "0x43Ee0243eA8CF02f7087d8B16C8D2007CC9c7cA2", "aUSDC leg"),
    ("USDT",  "0xAbAb980f0eCB232D52f422C6B68D25C3d0c18E3e", "aUSDT leg"),
    ("weETH", "0x087b40429637F5366175b1C9379613b01d00a860", "weETH leg"),
    ("DAI",   "0x20e934c725b6703f0ac696f1689008057db9ac44", "DAI leg"),
]

BLOCKS_PER_YEAR = 7200 * 365


def main():
    argv = sys.argv[1:]
    n, pos = 8, []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--n":
            n = int(argv[i + 1])
            i += 2
            continue
        if a.startswith("--n="):
            n = int(a.split("=", 1)[1])
            i += 1
            continue
        if a.startswith("--"):
            raise SystemExit(f"unknown flag {a}")
        pos.append(a)
        i += 1
    head = int(pos[0]) if pos else int(rpc("eth_blockNumber", []), 16)
    if head < 1_000_000:
        raise SystemExit(f"refusing pin {head}: not a mainnet block (argument parsed as a number?)")
    pin = head - 1  # rule 90: head may be mid-state
    pins = [pin - k for k in range(n - 1, -1, -1)]

    print(f"# am-vault-fee-drag rpc={nav.RPC} head={head} pin={pin} n={n}")
    print(f"# pins {pins[0]}..{pins[-1]}")

    for name, vault, note in VAULTS:
        ta, ts = [], []
        for b in pins:
            try:
                ta.append(as_int(call(vault, SEL_TA, b)))
                ts.append(as_int(call(vault, SEL_TS, b)))
            except Exception as e:  # noqa: BLE001
                print(f"\n== {name} {vault} {note}\n   READ FAILED at {b}: {e}")
                ta = None
                break
        if ta is None:
            continue
        if ta[0] == 0 and ts[0] == 0:
            code = rpc("eth_getCode", [vault, hex(pins[0])])
            try:
                asset_raw = as_int(call(vault, sel("asset()"), pins[0]))
                asset = "0x" + hex(asset_raw)[2:].rjust(40, "0")
            except Exception as e:  # noqa: BLE001
                asset = f"asset() reverted: {e}"
            kind = "EMPTY_VAULT" if len(code) > 4 and asset.startswith("0x") else "WRONG_ADDRESS"
            print(f"\n== {name} {vault} {note}")
            print(f"   code={len(code)//2} bytes asset()={asset} totalAssets=0 totalSupply=0")
            print(f"   {kind}: a zero supply is a real state, not a flat read; "
                  f"no drag can exist where nothing is deposited (rule 102)")
            continue
        d = [ta[i + 1] - ta[i] for i in range(len(ta) - 1)]
        ds = [ts[i + 1] - ts[i] for i in range(len(ts) - 1)]
        distinct = sorted(set(d))
        supply_moved = any(x != 0 for x in ds)
        if len(distinct) == 1:
            shape = "CONSTANT"
        elif len(distinct) <= 3:
            shape = "NEAR_CONSTANT"
        else:
            shape = "STEPPED"
        print(f"\n== {name} {vault}  {note}")
        print(f"   totalAssets[{pins[0]}] = {ta[0]}")
        print(f"   totalSupply[{pins[0]}] = {ts[0]}")
        for i in range(len(d)):
            print(f"   blk {pins[i+1]:>9} totalAssets={ta[i+1]:>26} d_ta={d[i]:>18} d_supply={ds[i]:>12}")
        print(f"   shape={shape} distinct_deltas={len(distinct)} {distinct[:4]}")
        print(f"   supply_moved={supply_moved}")
        mode_d = max(set(d), key=d.count)
        if len(distinct) <= 2 and ta[-1] > 0:
            per_yr = mode_d * BLOCKS_PER_YEAR / ta[-1]
            print(f"   modal step {mode_d} wei/blk ({d.count(mode_d)}/{len(d)} blocks) "
                  f"-> {per_yr*100:+.7f} %/yr (7,200 blk/day x 365; "
                  f"{'drag' if mode_d < 0 else 'accrual'})")
            print(f"   per-block rate {abs(mode_d)/ta[-1]:.6e}  "
                  f"matches M-442 (-2291103532368) = {mode_d == -2291103532368}")
        else:
            print("   not annualised (rule 111: a stepped window is not a rate)")


if __name__ == "__main__":
    main()
