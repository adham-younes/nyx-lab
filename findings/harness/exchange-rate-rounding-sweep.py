#!/usr/bin/env python3
"""S70 / M-227..: which rounding mode does the router lens `getIpTokenExchangeRate` use?

S69/M-222 left a 1-wei UNKNOWN: on weETH the lens returns floor(LP*1e18/supply)+1 while a
same-block stETH control returns the exact floor. Two explanations survived: a ceiling in the
weETH path, or a 1-wei difference in the LP the lens reads. This probe adds the missing
candidate — half-up (`IporMath.division(x,y) = (x + y/2)/y`, the formula S25 read in the deployed
BaseV1 source) — and then discriminates by measuring many pins.

The discriminator: half-up == floor+1 iff the division remainder > supply/2, else == floor.
Across Lido's daily stETH rebases the remainder is effectively random, so a run of pins in which
the lens tracks half-up exactly (and tracks floor/ceil only by accident) identifies the mode.
weETH has zero flow since pin 26,704,531, so its remainder is frozen; its pins are a repeat of
one trial, not independent evidence.

Read-only: eth_call only (no transaction, no fork, no gate).

usage: python3 exchange-rate-rounding-sweep.py [head_block] [--pins N] [--step K]
env:   RPC          head-state endpoint (default publicnode)
       ARCHIVE_RPC  archive endpoint for historical pins (default tenderly public gateway)
"""
import importlib.util
import json
import os
import sys
import time

_here = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("nav", os.path.join(_here, "pools-am-nav-probe.py"))
nav = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(nav)

sel, call, words, as_int, addr_word = nav.sel, nav.call, nav.words, nav.as_int, nav.addr_word

ROUTER = "0x16d104009964e694761C0bf09d7Be49B7E3C26fd"    # in-scope IporProtocolRouterProxy

POOLS = {
    # name: (asset used as lens key, treasury proxy, ipToken)
    "stETH": ("0xae7ab96520DE3A18E5e111B5EaAb095312D7fE84",
              "0x63395edaf74a80aa1155db7cd9bba976a88dee4e",
              "0xc40431b6c510aeb45fbb5e21e40d49f12b0c1f0c"),
    "weETH": ("0xcd5fe23c85820f7b72d0926fc9b05b43e359b7ee",
              "0xcc2ff2d38666723ea56c122097f6215b90d74196",
              "0xac5b04988bc71bee96f8d93040777db3ef166125"),
}

HEAD_RPC = os.environ.get("RPC", "https://ethereum-rpc.publicnode.com")
ARCHIVE_RPC = os.environ.get("ARCHIVE_RPC", "https://gateway.tenderly.co/public/mainnet")
PUBLICNODE_WINDOW = 128          # state is pruned beyond this on a full node


def at(endpoint, method, params, tries=3):
    nav.RPC = endpoint
    for i in range(tries):
        try:
            return nav.rpc(method, params)
        except Exception as e:                                   # noqa: BLE001
            if i == tries - 1:
                raise
            time.sleep(1.5 * (i + 1))


def measure(pin, endpoint):
    rows = []
    for name, (asset, tre, ipt) in POOLS.items():
        supply = as_int(at(endpoint, "eth_call", [{"to": ipt, "data": sel("totalSupply()")},
                                                 hex(pin)]))
        lp = as_int(at(endpoint, "eth_call", [{"to": tre, "data": sel("getLiquidityPoolBalance()")},
                                             hex(pin)]))
        lens = as_int(at(endpoint, "eth_call",
                         [{"to": ROUTER, "data": sel("getIpTokenExchangeRate(address)") + addr_word(asset)},
                          hex(pin)]))
        num = lp * 10 ** 18
        floor = num // supply
        rem = num % supply
        half_up = (num + supply // 2) // supply
        ceil = floor + (1 if rem else 0)
        match = "half_up" if lens == half_up else ("floor" if lens == floor else
                                                  ("ceil" if lens == ceil else "NONE"))
        rows.append(dict(pin=pin, pool=name, lp=lp, supply=supply, lens=lens, floor=floor,
                         half_up=half_up, ceil=ceil, rem=rem, rem_gt_half=rem > supply // 2,
                         lens_minus_floor=lens - floor, match=match))
    return rows


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    opts = {a.split("=")[0]: a.split("=")[1] for a in sys.argv[1:] if a.startswith("--") and "=" in a}
    npins = int(opts.get("--pins", 8))
    step = int(opts.get("--step", 7200))
    head = int(args[0]) if args else int(at(HEAD_RPC, "eth_blockNumber", []), 16)
    pins = [head - step * k for k in range(npins)]

    print(f"# head={head} pins={pins}")
    print(f"# head_rpc={HEAD_RPC} archive_rpc={ARCHIVE_RPC}")
    allrows = []
    for pin in pins:
        endpoint = HEAD_RPC if head - pin <= PUBLICNODE_WINDOW else ARCHIVE_RPC
        print(f"\n## pin {pin} via {'head' if endpoint == HEAD_RPC else 'archive'}")
        try:
            rows = measure(pin, endpoint)
        except Exception as e:                                   # noqa: BLE001
            print(f"   FAIL {e}")
            continue
        allrows.extend(rows)
        for r in rows:
            print(f"   {r['pool']:5s} lp={r['lp']} supply={r['supply']} lens={r['lens']} "
                  f"floor={r['floor']} half_up={r['half_up']} ceil={r['ceil']} "
                  f"rem>{'S/2' if r['rem_gt_half'] else 'S/2? no'} lens-floor={r['lens_minus_floor']:+d} "
                  f"=> {r['match']}")

    print("\n## summary")
    for pool in POOLS:
        rs = [r for r in allrows if r["pool"] == pool]
        n = len(rs)
        print(f"   {pool:5s} trials={n} match_half_up={sum(r['match'] == 'half_up' for r in rs)} "
              f"match_floor={sum(r['match'] == 'floor' for r in rs)} "
              f"match_ceil={sum(r['match'] == 'ceil' for r in rs)} "
              f"none={sum(r['match'] == 'NONE' for r in rs)} "
              f"distinct_remainders={len({r['rem'] for r in rs})} "
              f"rem_gt_half={sum(r['rem_gt_half'] for r in rs)}")

    stamp = time.strftime("%Y%m%dT%H%MZ", time.gmtime())
    outdir = os.path.join(_here, "..", "snapshots", f"rate-rounding-sweep-{stamp}")
    os.makedirs(outdir, exist_ok=True)
    with open(os.path.join(outdir, "sweep.json"), "w") as f:
        json.dump(dict(head=head, pins=pins, rows=allrows), f, indent=1)
    print(f"\n# raw -> {os.path.normpath(outdir)}/sweep.json")


if __name__ == "__main__":
    main()
