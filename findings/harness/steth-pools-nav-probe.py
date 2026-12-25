#!/usr/bin/env python3
"""S25 / M-077: is the stETH pool's AM leg valued at NAV, and can a redeemer be paid?

Read-only: eth_call only (no transaction, no fork).

AmmPoolsServiceStEth inherits AmmPoolsServiceBaseV1: `_getExchangeRate` is called with
IAmmTreasuryBaseV2(ammTreasury).getLiquidityPoolBalance() as the liquidity pool balance,
and AmmLib prices the ipToken as (liquidityPoolBalance - soap)/supply.  The AM leg is read
a second way inside the vault: AmmLib.getAccruedBalance values it at
IERC4626(am).maxWithdraw(treasury).  So the same H1 as S24 applies to this vault:

    H1: maxWithdraw(treasury) < convertToAssets(balanceOf(treasury))  ->  depositors mint
        below NAV, redeemers are paid below NAV, and a redeem larger than the treasury
        float can revert because the pool cannot pull its own assets out of the vault.

Unlike the legacy pools (float 2.7k USDC of 90k LP) the stETH pool keeps almost ALL of its
asset in the vault, so the float/vault split is measured explicitly.

usage: python3 steth-pools-nav-probe.py [block]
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

SERVICE = "0xcd96BA8995E6e0146df363b80e6f1F2B93fbEbBc"   # AmmPoolsServiceStEth (impl of the in-scope router's stETH routes)
ROUTER = "0x16d104009964e694761C0bf09d7Be49B7E3C26fd"    # in-scope IporProtocolRouterProxy


def immutable(addr, sig, block):
    return call(addr, sel(sig), block)


def main():
    block = int(sys.argv[1]) if len(sys.argv) > 1 else int(rpc("eth_blockNumber", []), 16)
    print(f"# block={block}")
    for sig in ["asset()", "ipToken()", "ammTreasury()", "ammStorage()", "ammAssetManagement()",
                "stEth()", "wEth()", "redeemFeeRate()", "autoRebalanceThresholdMultiplier()",
                "getLiquidityPoolBalance()", "getBalance()", "getAccruedBalance()"]:
        print(f"#   sel {sig} = {sel(sig)}")

    cfg = {}
    for sig in ["asset()", "ipToken()", "ammTreasury()", "ammStorage()", "ammAssetManagement()",
                "stEth()", "wEth()"]:
        cfg[sig[:-2]] = "0x" + as_int(immutable(SERVICE, sig, block)).to_bytes(20, "big").hex()
    for sig in ["redeemFeeRate()", "autoRebalanceThresholdMultiplier()"]:
        cfg[sig[:-2]] = as_int(immutable(SERVICE, sig, block))
    for k, v in cfg.items():
        print(f"   cfg.{k} = {v}")

    asset, tre, am, sto, ipt = cfg["asset"], cfg["ammTreasury"], cfg["ammAssetManagement"], cfg["ammStorage"], cfg["ipToken"]
    dec = as_int(call(asset, sel("decimals()"), block))
    print(f"   asset.decimals = {dec}  asset.symbol = {bytes.fromhex(call(asset, sel('symbol()'), block)[2:])[:32].decode(errors='replace').strip(chr(0))}")

    float_ = as_int(call(asset, sel("balanceOf(address)") + addr_word(tre), block))
    lp_tr = as_int(call(tre, sel("getLiquidityPoolBalance()"), block))
    st = words(call(sto, sel("getBalance()"), block))
    cpf, crf, lp_st, vault_st = (int(x, 16) for x in st[:4])
    supply = as_int(call(ipt, sel("totalSupply()"), block))
    shares = as_int(call(am, sel("balanceOf(address)") + addr_word(tre), block))
    nav_ = as_int(call(am, sel("convertToAssets(uint256)") + word(shares), block))
    mw = as_int(call(am, sel("maxWithdraw(address)") + addr_word(tre), block))
    ta = as_int(call(am, sel("totalAssets()"), block))
    ts = as_int(call(am, sel("totalSupply()"), block))
    idle = as_int(call(asset, sel("balanceOf(address)") + addr_word(am), block))
    am_asset = "0x" + as_int(call(am, sel("asset()"), block)).to_bytes(20, "big").hex()
    try:
        md = as_int(call(am, sel("maxDeposit(address)") + addr_word(tre), block))
    except RuntimeError as e:
        md = f"err {e}"

    print(f"   storage.getBalance = collatPF {cpf} collatRF {crf} liquidityPool {lp_st} vault {vault_st}")
    print(f"   ipToken.totalSupply = {supply} ({supply/1e18:.18f})")
    print(f"   treasury float (asset.balanceOf(treasury)) = {float_} ({float_/1e18:.18f} stETH)")
    print(f"   treasury.getLiquidityPoolBalance()          = {lp_tr} ({lp_tr/1e18:.18f})")
    print(f"   ratio float / LP = {float_/lp_tr*100 if lp_tr else 0:.6f} %")
    print(f"   am.asset = {am_asset}  (matches pool asset: {am_asset.lower()==asset.lower()})")
    print(f"   am.balanceOf(treasury)   = {shares} shares")
    print(f"   am.convertToAssets       = {nav_} ({nav_/1e18:.18f})   <- NAV")
    print(f"   am.maxWithdraw(treasury) = {mw} ({mw/1e18:.18f})   <- what the pool can pull")
    print(f"   NAV - maxWithdraw        = {nav_-mw} wei")
    print(f"   am.totalAssets={ta} ({ta/1e18:.18f}) am.totalSupply={ts} am idle={idle} ({idle/1e18:.18f})")
    print(f"   am.maxDeposit(treasury)  = {md}")

    # rate as the service computes it, and the same with NAV substituted for maxWithdraw
    r_pool = as_int(call(ROUTER, sel("getIpTokenExchangeRate(address)") + addr_word(asset), block))
    r_nav = (lp_st + nav_ - vault_st) * 10**18 // supply if supply else 0
    r_mw = (lp_st + mw - vault_st) * 10**18 // supply if supply else 0
    print(f"   lens router.getIpTokenExchangeRate   = {r_pool} ({r_pool/1e18:.18f})")
    print(f"   computed (lp_storage + maxWithdraw - vault)/supply = {r_mw} ({r_mw/1e18:.18f})")
    print(f"   computed (lp_storage + NAV         - vault)/supply = {r_nav} ({r_nav/1e18:.18f})")
    one = 10**18
    if r_pool and r_nav:
        print(f"   1.0 stETH deposit mints at lens/maxWithdraw/NAV: "
              f"{one*10**18//r_pool} / {one*10**18//r_mw} / {one*10**18//r_nav} ipstETH wei")
    print(f"   treasury.getLiquidityPoolBalance() vs lp_storage+maxWithdraw-vault: "
          f"{lp_tr} vs {lp_st + mw - vault_st} (delta {lp_tr - (lp_st + mw - vault_st)})")
    print(f"   H1 (vault understates NAV): {'YES' if nav_ > mw else 'NO'}")


if __name__ == "__main__":
    main()
