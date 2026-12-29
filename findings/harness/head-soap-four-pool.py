#!/usr/bin/env python3
"""s57 / M-301: measure the SOAP term of every in-scope pool at head, exactly.

Why: the standing watch reads `lens_rate` and compares it with `GLPB*1e18//supply`; a 1-wei
difference was read as "soap ~ 0, book empty" (S83/M-300) - an INFERENCE. The lens formula is
N = GLPB - soap (S81/M-284), so soap is measurable directly from the storage indicators plus the
oracle accrued IBT price, with no lens involved. This harness replaces the inference with the
measurement for all four pools and cross-checks the ported rate against the lens (positive control).

Read-only: eth_call / eth_getBlockByNumber. No transaction, no fork, no gate operation.

  NYX_RPC=https://eth.drpc.org python3 head-soap-four-pool.py [block|latest] [span]
"""
import importlib.util
import json
import os
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("lensport", os.path.join(HERE, "legacy-numerator-soap.py"))
L = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(L)

ROUTER = "0x16d104009964e694761C0bf09d7Be49B7E3C26fd"
ORACLE = "0x421C69EAa54646294Db30026aeE80D01988a6876"

POOLS = {
    "stETH": {
        "asset": "0xae7ab96520DE3A18E5e111B5EaAb095312D7fE84",
        "ip": "0xc40431b6C510AeB45Fbb5e21E40D49F12b0c1F0c",
        "treasury": "0x63395EDAF74a80aa1155dB7Cd9BBA976a88DeE4E",
        "storage": "0x08a8Ec037DF2e54194B397cd7c761631440197c6",  # out of scope (read-only input)
    },
    "weETH": {
        "asset": "0xCd5fE23C85820F7B72D0926FC9b05b43E359b7ee",
        "ip": "0xaC5B04988BC71bEE96f8D93040777Db3ef166125",
        "treasury": "0xcC2fF2D38666723ea56c122097F6215B90d74196",
        "storage": "0x77Fe3a8E8d1d73Df54Ca07674Bf1bD6C5841e3b5",
    },
    "USDC": {
        "asset": "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48",
        "ip": "0x7c0e72f431FD69560D951e4C04A4de3657621a88",
        "treasury": "0x137000352B4ed784e8fa8815d225c713AB2e7Dc9",
        "storage": "0xB3d1c1aB4D30800162da40eb18B3024154924ba5",
    },
    "USDT": {
        "asset": "0xdAC17F958D2ee523a2206206994597C13D831ec7",
        "ip": "0x9Bd2177027edEE300DC9F1fb88F24DB6e5e1edC6",
        "treasury": "0x28BC58e600eF718B9E97d294098abecb8c96b687",
        "storage": "0x364f116352EB95033D73822bA81257B8c1f5B1CE",
    },
}

SEL_BOOK = "0x6c2c986e"      # getBalance() -> (collateralPayFixed, collateralReceiveFixed, swapCollateral?, notional?)
SEL_SOAP = "0xcab41820"      # getSoapIndicators() -> 2 x 5 words
SEL_SUPPLY = "0x18160ddd"    # totalSupply()
SEL_GLPB = L.sel("getLiquidityPoolBalance()")
SEL_IBT = L.sel("calculateAccruedIbtPrice(address,uint256)")
SEL_LENS_RATE = L.sel("getIpTokenExchangeRate(address)")


def measure(name, blk):
    p = POOLS[name]
    d = {"pool": name, "blk": blk}
    ts = L.block_ts(blk)
    d["ts"] = ts
    book = L.words(L.call(p["storage"], SEL_BOOK, blk), 4)
    d["book"] = book
    soaps = L.words(L.call(p["storage"], SEL_SOAP, blk), 10)
    d["si_raw"] = soaps
    ibt = L.words(L.call(ORACLE, SEL_IBT + p["asset"].lower()[2:].rjust(64, "0") + f"{ts:064x}", blk), 1)
    d["ibt"] = ibt[0] if ibt else None
    glpb = L.words(L.call(p["treasury"], SEL_GLPB, blk), 1)
    d["glpb"] = glpb[0] if glpb else None
    supply = L.words(L.call(p["ip"], SEL_SUPPLY, blk), 1)
    d["supply"] = supply[0] if supply else None
    lens = L.words(L.call(ROUTER, SEL_LENS_RATE + p["asset"].lower()[2:].rjust(64, "0"), blk), 1)
    d["lens_rate"] = lens[0] if lens else None
    if soaps and d["ibt"] is not None:
        pf, rf = L.soap_legs(soaps[0:5], soaps[5:10], ts, d["ibt"])
        d["soap_pf"], d["soap_rf"], d["soap"] = pf, rf, pf + rf
        if d["glpb"] is not None:
            d["n"] = d["glpb"] - d["soap"]
            if d["supply"]:
                d["rate_port"] = L.ipor_division(d["n"] * L.WAD, d["supply"])
    return d


def show(d):
    print(f"[{d['pool']}] blk {d['blk']} ts={d['ts']}")
    print(f"   book        = {d['book']}")
    print(f"   si_raw      = {d['si_raw']}")
    print(f"   ibt_price   = {d['ibt']}")
    print(f"   glpb        = {d['glpb']}")
    print(f"   supply      = {d['supply']}")
    print(f"   soap_pf     = {d.get('soap_pf')}")
    print(f"   soap_rf     = {d.get('soap_rf')}")
    print(f"   soap        = {d.get('soap')}")
    print(f"   N_port      = {d.get('n')}")
    print(f"   rate_port   = {d.get('rate_port')}")
    print(f"   rate_lens   = {d['lens_rate']}")
    if d.get("rate_port") is not None and d["lens_rate"] is not None:
        print(f"   dRate       = {d['rate_port'] - d['lens_rate']} "
              f"{'MATCH' if d['rate_port'] == d['lens_rate'] else 'MISMATCH'}")
        if d["supply"]:
            lens_n = d["supply"] * d["lens_rate"] // L.WAD
            print(f"   N_lens      = {lens_n}  dN = {d['n'] - lens_n}")
    print()


# ---------------------------------------------------------------- legacy lens decomposition
# The USDC/USDT treasuries are the legacy build: no getLiquidityPoolBalance() (S6/M-010), so the
# lens N cannot be read that way. Hypothesis under test: N_legacy = storedLP + (AM_value - storedVault),
# i.e. the same "cash + AM mark" numerator with no soap term at all.
AM = {
    "USDC": "0x43Ee0243eA8CF02f7087d8B16C8D2007CC9c7cA2",
    "USDT": "0xAbAb980f0eCB232D52f422C6B68D25C3d0c18E3e",
}
SEL_EXT_BAL = L.sel("getExtendedBalance()")


def measure_legacy(name, blk):
    p = POOLS[name]
    d = {"pool": name, "blk": blk}
    eb = L.words(L.call(p["storage"], SEL_EXT_BAL, blk), 6)
    d["ext_balance"] = eb
    am = AM[name]
    shares = L.words(L.call(am, L.sel("balanceOf(address)") + p["treasury"].lower()[2:].rjust(64, "0"), blk), 1)
    ta = L.words(L.call(am, L.sel("totalAssets()"), blk), 1)
    ts_ = L.words(L.call(am, L.sel("totalSupply()"), blk), 1)
    cta = L.words(L.call(am, L.sel("convertToAssets(uint256)") + f"{shares[0]:064x}", blk), 1) if shares else None
    d["am_shares"], d["am_total_assets"], d["am_total_supply"] = shares[0], ta[0], ts_[0]
    d["am_value_cta"] = cta[0] if cta else None
    supply = L.words(L.call(p["ip"], SEL_SUPPLY, blk), 1)
    d["supply"] = supply[0] if supply else None
    lens = L.words(L.call(ROUTER, SEL_LENS_RATE + p["asset"].lower()[2:].rjust(64, "0"), blk), 1)
    d["lens_rate"] = lens[0] if lens else None
    if eb and d["am_value_cta"] is not None:
        stored_lp, stored_vault = eb[2], eb[3]
        # the AM vault is denominated in the pool asset: convertToAssets() returns asset units,
        # the storage books are wad. Scale before comparing (USDC/USDT vault = 6 decimals).
        dec = 6 if name in ("USDC", "USDT") else 18
        am_wad = d["am_value_cta"] * 10 ** (18 - dec)
        d["am_value_wad"] = am_wad
        d["stored_lp"], d["stored_vault"] = stored_lp, stored_vault
        d["am_delta"] = am_wad - stored_vault
        d["n_legacy"] = stored_lp + d["am_delta"]
        d["n_lens"] = d["supply"] * d["lens_rate"] // L.WAD
        d["dN"] = d["n_legacy"] - d["n_lens"]
        d["rate_port"] = L.ipor_division(d["n_legacy"] * L.WAD, d["supply"])
        d["dRate"] = d["rate_port"] - d["lens_rate"]
    return d


def show_legacy(d):
    print(f"[{d['pool']} legacy] blk {d['blk']}")
    print(f"   getExtendedBalance = {d['ext_balance']}  (collatPF,collatRF,storedLP,storedVault,pubFee,treasury)")
    print(f"   AM shares={d['am_shares']} totalAssets={d['am_total_assets']} totalSupply={d['am_total_supply']}")
    print(f"   AM convertToAssets(shares) = {d['am_value_cta']}")
    print(f"   storedLP={d.get('stored_lp')} storedVault={d.get('stored_vault')} am_delta={d.get('am_delta')}")
    print(f"   N_legacy={d.get('n_legacy')} N_lens={d.get('n_lens')} dN={d.get('dN')}")
    print(f"   rate_port={d.get('rate_port')} rate_lens={d['lens_rate']} dRate={d.get('dRate')}")
    print()


def main(argv):
    arg = argv[1] if len(argv) > 1 else "latest"
    span = int(argv[2]) if len(argv) > 2 else 2
    head = int(L.rpc("eth_blockNumber", []), 16) if arg == "latest" else int(arg, 0)
    print(f"# head={head} rpc={L.RPC} span={span}")
    out = {"head": head, "rpc": L.RPC, "rows": [], "legacy": []}
    for off in range(span):
        for name in POOLS:
            d = measure(name, head - off)
            show(d)
            out["rows"].append(d)
        for name in AM:
            d = measure_legacy(name, head - off)
            show_legacy(d)
            out["legacy"].append(d)
    if os.environ.get("NYX_OUT"):
        with open(os.environ["NYX_OUT"], "w") as f:
            json.dump(out, f, indent=1)
        print(f"# wrote {os.environ['NYX_OUT']}")


if __name__ == "__main__":
    main(sys.argv)
