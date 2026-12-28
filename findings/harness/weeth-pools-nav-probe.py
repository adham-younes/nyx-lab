#!/usr/bin/env python3
"""S69 / weETH backing measured through the weETH lane's own route.

Read-only: eth_call only (no transaction, no fork, no gate).

Why this exists: S68/M-217 left weETH backing UNMEASURED because two wrong routes were
tried (router lens -> IPOR_017, storage.getExtendedBalance -> empty revert). The weETH pool
is BaseV1, so its own route is:

    service 0x6966defb (AmmPoolsServiceWeEth)  -> asset/ipToken/ammTreasury/ammStorage/ammAM
    treasury (AmmTreasuryBaseV2).getLiquidityPoolBalance() = float + maxWithdraw(treasury) - buckets
    ipweETH.totalSupply() is the liability side

Exit capacity is a second axis: base `_redeem` pays the asset out of the treasury float and
can pull from the AM only up to `maxWithdraw(treasury)`, so

    exit_capacity = weETH.balanceOf(treasury) + am.maxWithdraw(treasury)

must cover a full-supply redemption at the measured rate, otherwise the last LP out is
short (a real, payable-if-reachable finding).

usage: python3 weeth-pools-nav-probe.py [block]
"""
import importlib.util
import json
import os
import sys

_here = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("nav", os.path.join(_here, "pools-am-nav-probe.py"))
nav = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(nav)

sel, call, rpc, words, as_int, word, addr_word = (
    nav.sel, nav.call, nav.rpc, nav.words, nav.as_int, nav.word, nav.addr_word)

SERVICE = "0x6966defb920d4d0aa8886feddc7f84e1b1c5a318"   # AmmPoolsServiceWeEth (router delegatecall target)
ROUTER = "0x16d104009964e694761C0bf09d7Be49B7E3C26fd"    # in-scope IporProtocolRouterProxy
WETH = "0xC02aaA39b223FE8D0A0e5C4F27eAD9083C756Cc2"
EETH = "0x35fA164735182de50811E8e2E824cFb9f611c665"      # ether.fi eETH
EETH_LP = "0x308861A430be4cce5502d0A12724771Fc6DaF216"   # ether.fi LiquidityPool


def main():
    block = int(sys.argv[1]) if len(sys.argv) > 1 else int(rpc("eth_blockNumber", []), 16)
    print(f"# block={block} rpc={nav.RPC}")
    print(f"#   head={rpc('eth_blockNumber', [])}")

    cfg = {}
    for sig in ("asset()", "ipToken()", "ammTreasury()", "ammStorage()", "ammAssetManagement()",
                "wEth()"):
        raw = as_int(call(SERVICE, sel(sig), block))
        cfg[sig[:-2]] = "0x" + raw.to_bytes(20, "big").hex()
    cfg["redeemFeeRate"] = as_int(call(SERVICE, sel("redeemFeeRate()"), block))
    for k, v in cfg.items():
        print(f"   cfg.{k} = {v}")

    asset, tre, am, sto, ipt = (cfg["asset"], cfg["ammTreasury"], cfg["ammAssetManagement"],
                                cfg["ammStorage"], cfg["ipToken"])

    # wiring cross-check: treasury/storage must point at the same ipToken/asset
    tre_asset = "0x" + as_int(call(tre, sel("asset()"), block)).to_bytes(20, "big").hex() \
        if True else None
    print(f"   treasury.asset() = {tre_asset}  (service.asset() = {asset}) "
          f"{'SAME' if tre_asset.lower() == asset.lower() else 'DIFF'}")
    ipt_tre = as_int(call(ipt, sel("balanceOf(address)") + addr_word(tre), block))
    print(f"   ipweETH.balanceOf(treasury) = {ipt_tre}")

    # ---- treasury (AmmTreasuryBaseV2) -------------------------------------
    lp = as_int(call(tre, sel("getLiquidityPoolBalance()"), block))
    bal = words(call(sto, sel("getBalance()"), block))
    named = ["totalCollateralPayFixed", "totalCollateralReceiveFixed", "iporPublicationFee",
             "treasury", "totalLiquidationDepositBalance"]
    b = dict(zip(named, (int(x, 16) for x in bal[:5])))
    try:
        acc = words(call(tre, sel("getAccruedBalance()"), block))
        acc_s = [int(x, 16) for x in acc]
        if len(acc_s) >= 2 and acc_s[0] > 2 ** 255:
            acc_s = [x - 2 ** 256 for x in acc_s]
        acc_str = acc_s
    except Exception as e:  # noqa: BLE001
        acc_str = f"REVERT {e}"

    # ---- asset-side -------------------------------------------------------
    dec = as_int(call(asset, sel("decimals()"), block))
    scale = 10 ** dec
    float_tre = as_int(call(asset, sel("balanceOf(address)") + addr_word(tre), block))
    float_router = as_int(call(asset, sel("balanceOf(address)") + addr_word(ROUTER), block))
    shares = as_int(call(am, sel("balanceOf(address)") + addr_word(tre), block))
    am_asset = "0x" + as_int(call(am, sel("asset()"), block)).to_bytes(20, "big").hex()
    nav_am = as_int(call(am, sel("convertToAssets(uint256)") + word(shares), block))
    mw = as_int(call(am, sel("maxWithdraw(address)") + addr_word(tre), block))
    ta = as_int(call(am, sel("totalAssets()"), block))
    ts = as_int(call(am, sel("totalSupply()"), block))
    try:
        md = as_int(call(am, sel("maxDeposit(address)") + addr_word(tre), block))
    except Exception:  # noqa: BLE001
        md = -1
    idle_am = as_int(call(asset, sel("balanceOf(address)") + addr_word(am), block))

    # ---- liability side ---------------------------------------------------
    supply = as_int(call(ipt, sel("totalSupply()"), block))
    wad_asset = 10 ** (18 - dec)
    mw_wad = mw * wad_asset
    bucket_sum = (b["totalCollateralPayFixed"] + b["totalCollateralReceiveFixed"]
                  + b["iporPublicationFee"] + b["treasury"]
                  + b["totalLiquidationDepositBalance"])
    recomputed_lp = float_tre * wad_asset + mw_wad - bucket_sum
    rate_gross = lp * 10 ** 18 // supply if supply else 0
    rate_nav = ((float_tre * wad_asset + nav_am * wad_asset - bucket_sum) * 10 ** 18 // supply
                if supply else 0)
    redeem_owed_wad = supply * rate_gross // 10 ** 18          # gross, before the fee
    exit_capacity_wad = (float_tre + mw) * wad_asset
    exit_gap_wad = exit_capacity_wad - redeem_owed_wad

    print("\n== treasury / storage")
    for k, v in b.items():
        print(f"   storage.{k:<28} = {v}")
    print(f"   storage.bucket_sum                 = {bucket_sum}")
    print(f"   treasury.getLiquidityPoolBalance() = {lp} ({lp/1e18:.18f} wad)")
    print(f"   recomputed (float+maxWithdraw-buckets) = {recomputed_lp} "
          f"(delta {recomputed_lp - lp})")
    print(f"   treasury.getAccruedBalance() = {acc_str}")

    print("\n== asset leg")
    print(f"   asset={asset} decimals={dec}  am={am} am.asset()={am_asset}")
    print(f"   float {asset} treasury = {float_tre} ({float_tre/scale:.18f})")
    print(f"   float {asset} router   = {float_router} ({float_router/scale:.18f})")
    print(f"   AM shares(treasury) = {shares}; convertToAssets = {nav_am} "
          f"({nav_am/scale:.18f}) ; maxWithdraw = {mw} ({mw/scale:.18f})")
    print(f"   AM totalAssets={ta} totalSupply={ts} idle {asset}={idle_am} maxDeposit={md}")
    print(f"   NAV - maxWithdraw gap = {nav_am - mw} wei")

    print("\n== liability leg")
    print(f"   ipweETH.totalSupply = {supply} ({supply/1e18:.18f} wad)")
    print(f"   rate_gross = LP/supply         = {rate_gross} ({rate_gross/1e18:.18f})")
    print(f"   rate_nav   = NAV-based         = {rate_nav} ({rate_nav/1e18:.18f})")
    print(f"   redeemFeeRate = {cfg['redeemFeeRate']} ({cfg['redeemFeeRate']/1e18:.18f})")
    net_owed = redeem_owed_wad - redeem_owed_wad * cfg["redeemFeeRate"] // 10 ** 18
    print(f"   full-supply redeem gross owed  = {redeem_owed_wad} wad")
    print(f"   full-supply redeem net  owed   = {net_owed} wad")
    print(f"   exit_capacity (float+maxWithdraw)= {exit_capacity_wad} wad")
    print(f"   EXIT GAP (capacity - gross)     = {exit_gap_wad} wad "
          f"({'COVERED' if exit_gap_wad >= 0 else 'SHORT'})")
    if supply:
        print(f"   backing ratio float+AM / supply = {(float_tre + mw) / (supply / 1e18 if dec == 18 else supply * scale / 1e18):.18f}")

    # ---- cross-checks against independent roads ---------------------------
    print("\n== cross-checks")
    for label, addr, sig in (
            ("weETH.balanceOf(router)", asset, None),
            ("router.getIpTokenExchangeRate(weETH)", ROUTER, "getIpTokenExchangeRate(address)")):
        pass
    try:
        r = as_int(call(ROUTER, sel("getIpTokenExchangeRate(address)") + addr_word(asset), block))
        print(f"   router.getIpTokenExchangeRate(asset) = {r} "
              f"({'SAME' if r == rate_gross else 'DIFF'})")
    except Exception as e:  # noqa: BLE001
        print(f"   router.getIpTokenExchangeRate(asset) -> REVERT {e}")
    try:
        eeth_claim = as_int(call(EETH_LP, sel("getTotalEtherClaimOf(address)") + addr_word(tre), block))
        print(f"   ether.fi LP getTotalEtherClaimOf(treasury) = {eeth_claim}")
    except Exception as e:  # noqa: BLE001
        print(f"   ether.fi LP getTotalEtherClaimOf(treasury) -> REVERT {e}")
    print(f"   weETH totalSupply                = {as_int(call(asset, sel('totalSupply()'), block))}")
    print(f"   eETH  balanceOf(treasury)        = {as_int(call(EETH, sel('balanceOf(address)') + addr_word(tre), block))}")


if __name__ == "__main__":
    main()
