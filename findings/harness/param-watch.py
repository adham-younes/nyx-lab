#!/usr/bin/env python3
"""S109 / s82: economic AND authority-parameter watch (the gap the standing watch leaves open).

standing-watch.sh compares wiring POINTERS, implementation code, pause flags, SOAP and
emergency ownership.  It does NOT read the numbers that decide value: pool caps, the
AM/treasury ratio, the auto-rebalance threshold, the redeem fee, the redeem collateral
ratio, or the addresses that hold the two fee-claim manager roles.  S106 closed the
structural surface (dispatch == ABI, no hidden selectors) and S108 reproduced the
economics, so the remaining risk is a CHANGE - and a change to any of those numbers or
roles is exactly what a current watch would miss.

This probe reads one canonical snapshot of every economic + authority parameter for the
five pools at one pin, diffs it against the committed baseline, and prints one line:

    PARAM <block> | keys=<n> drift=<k>

Any drift line names the key, the old value and the new value.  Report only: exit 0.

usage: python3 param-watch.py [block] [--update]
       --update rewrites findings/harness/param-baseline.json with the current snapshot.
"""
import importlib.util
import json
import os
import sys

_here = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("nav", os.path.join(_here, "pools-am-nav-probe.py"))
nav = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(nav)

sel, call, rpc, words, as_int, addr_word = (
    nav.sel, nav.call, nav.rpc, nav.words, nav.as_int, nav.addr_word)

RPC = os.environ.get("RPC", "https://eth.drpc.org")
nav.RPC = RPC

ROUTER = "0x16d104009964e694761C0bf09d7Be49B7E3C26fd"
LEGACY_SERVICE = "0x912AE5D95BD86F4aE6E580a0fA14A124C998f337"
STETH_SERVICE = "0xcd96BA8995E6e0146df363b80e6f1F2B93fbEbBc"
WEETH_SERVICE = "0x6966defb920d4d0aa8886feddc7f84e1b1c5a318"
WITHDRAW_MANAGER = "0xad88f84c152f9a65f71472235f9e8f3f63abee79"
BASELINE = os.path.join(_here, "param-baseline.json")

ASSETS = {
    "USDC": "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48",
    "USDT": "0xdAC17F958D2ee523a2206206994597C13D831ec7",
    "DAI": "0x6B175474E89094C44Da98b954EedeAC495271d0F",
    "stETH": "0xae7ab96520DE3A18E5e111B5EaAb095312D7fE84",
    "weETH": "0xCd5fE23C85820F7B72D0926FC9b05b43E359b7ee",
}
BASEV1_SERVICE = {"stETH": STETH_SERVICE, "weETH": WEETH_SERVICE}

# verified by behaviour at s82: idx2 = AmmStorage (0xB3d1 ipUSDC's storage proxy), idx3 = AmmTreasury
# (0x1370 answers getConfiguration() and holds the float), idx4 = assetManagement (only address whose
# asset()/totalAssets() answer).  Same name, different layout than the pools-service struct.
GOV_FIELDS = ("asset", "decimals", "ammStorage", "ammTreasury", "assetManagement",
              "poolsTreasury", "poolsTreasuryManager", "charlieTreasury", "charlieTreasuryManager")
GOV_ADDR = set(GOV_FIELDS) - {"decimals"}


def u(w):
    v = int(w, 16)
    return v - (1 << 256) if v >= (1 << 255) else v


def snap(block):
    out = {}
    head = rpc("eth_blockNumber", [])
    for name, asset in ASSETS.items():
        p = [u(x) for x in words(call(ROUTER, sel("getAmmPoolsParams(address)") + addr_word(asset), block))]
        out[f"{name}.maxLiquidityPoolBalance"] = p[0]
        out[f"{name}.autoRebalanceThreshold"] = p[1]
        out[f"{name}.ammTreasuryAndAssetManagementRatio"] = p[2]

        g = [u(x) for x in words(call(ROUTER, sel("getAmmGovernancePoolConfiguration(address)")
                                     + addr_word(asset), block))]
        for i, f in enumerate(GOV_FIELDS):
            out[f"{name}.gov.{f}"] = ("0x%040x" % g[i]) if f in GOV_ADDR else g[i]

        if name in BASEV1_SERVICE:
            svc = BASEV1_SERVICE[name]
            out[f"{name}.redeemFeeRate"] = u(call(svc, sel("redeemFeeRate()"), block))
            out[f"{name}.autoRebalanceThresholdMultiplier"] = u(
                call(svc, sel("autoRebalanceThresholdMultiplier()"), block))
        else:
            c = [u(x) for x in words(call(LEGACY_SERVICE, sel("getAmmPoolServiceConfiguration(address)")
                                         + addr_word(asset), block))]
            out[f"{name}.redeemFeeRate"] = c[6]
            out[f"{name}.redeemLpMaxCollateralRatio"] = c[7]
            out[f"{name}.autoRebalanceThresholdMultiplier"] = 1000  # constant in the legacy build

    out["withdrawManager.getWithdrawFee"] = u(call(WITHDRAW_MANAGER, sel("getWithdrawFee()"), block))
    out["withdrawManager.admin"] = "none"
    for sig in ("owner()", "getOwner()", "admin()", "getAdmin()", "governance()"):
        try:
            out["withdrawManager.admin"] = sig + "=0x%040x" % u(
                call(WITHDRAW_MANAGER, sel(sig), block))
            break
        except RuntimeError:
            continue
    out["head"] = head
    return out


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    upd = "--update" in sys.argv
    block = int(args[0]) if args else int(rpc("eth_blockNumber", []), 16)
    cur = snap(block)

    base = {}
    if os.path.exists(BASELINE):
        with open(BASELINE) as f:
            base = json.load(f).get("values", {})

    drift = [(k, base[k], cur[k]) for k in sorted(cur)
             if k != "head" and k in base and base[k] != cur[k]]
    missing = [k for k in sorted(cur) if k != "head" and k not in base]

    print(f"# param-watch rpc={RPC} block={block} head={cur['head']} baseline={'yes' if base else 'NO'}")
    for k in sorted(cur):
        if k == "head" or k in dict((d[0], 1) for d in drift):
            continue
        print(f"   {k:56s} {cur[k]}")
    for k, o, n in drift:
        print(f"PARAMDRIFT {k}: {o} -> {n}")
    for k in missing:
        print(f"PARAMNEW   {k}: {cur[k]}")
    print(f"PARAM {cur['head']} | keys={len(cur) - 1} drift={len(drift)} new={len(missing)}")
    if upd:
        with open(BASELINE, "w") as f:
            json.dump({"updated_block": block, "values": {k: v for k, v in cur.items() if k != "head"}},
                      f, indent=1, sort_keys=True)
            f.write("\n")
        print(f"# baseline written to {BASELINE}")


if __name__ == "__main__":
    main()
