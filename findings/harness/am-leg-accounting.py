#!/usr/bin/env python3
"""S98 / s71: IPOR's own accounting of the AM leg, and the redeem ceiling it implies.

Two measurements at ONE pin, both wei-exact and reproducible from clean state:

  A. ACCOUNTING.  AmmLib.getAccruedBalance values the AM position as
         IERC4626(am).maxWithdraw(ammTreasury)          (not convertToAssets)
     and AmmLib.getExchangeRate divides (accruedLiquidityPool - soap) by
     ipToken.totalSupply().  This probe recomputes the exchange rate from the
     raw components and compares it with the deployed lens
     (router.getIpTokenExchangeRate) to the wei.  For the BaseV1 pools
     (stETH/weETH) the same number arrives through
     AmmTreasuryBaseV2.getLiquidityPoolBalance(), whose decomposition is printed.

  B. PAYABILITY.  A legacy-pool redeem larger than the treasury float triggers
     _rebalanceIfNeededBeforeRedeem, which withdraws
         R = vault - (float + vault - op)*(1 - ratio)
     from the AM vault.  This probe brackets the vault's real instant-withdraw
     bound (M-343 method: `withdraw` from the treasury, steps > log2(hi-lo)),
     computes the largest redeem op whose R stays inside that bound, and then
     *directly* observes AM.withdraw(R) for a redeem above and below the ceiling.

Read-only: eth_call only.  No transaction, no fork.
usage: python3 am-leg-accounting.py [block]
"""
import importlib.util
import os
import sys

_here = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("nav", os.path.join(_here, "pools-am-nav-probe.py"))
nav = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(nav)

sel, call, words, as_int, word, addr_word = (
    nav.sel, nav.call, nav.words, nav.as_int, nav.word, nav.addr_word)

RPC = os.environ.get("RPC", "https://eth.drpc.org")
nav.RPC = RPC

ROUTER = "0x16d104009964e694761C0bf09d7Be49B7E3C26fd"
LEGACY_SERVICE = "0x912AE5D95BD86F4aE6E580a0fA14A124C998f337"
STETH_SERVICE = "0xcd96BA8995E6e0146df363b80e6f1F2B93fbEbBc"

ASSETS = {
    "USDC": "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48",
    "USDT": "0xdAC17F958D2ee523a2206206994597C13D831ec7",
    "DAI": "0x6B175474E89094C44Da98b954EedeAC495271d0F",
    "stETH": "0xae7ab96520DE3A18E5e111B5EaAb095312D7fE84",
    "weETH": "0xCd5fE23C85820F7B72D0926FC9b05b43E359b7ee",
}

LEGACY = ("USDC", "USDT", "DAI")
BASEV1 = ("stETH", "weETH")


def division(x, y):
    """IporMath.division: round half up."""
    return (x + y // 2) // y


def division_int(x, y):
    """IporMath.divisionInt: truncate toward zero."""
    q = abs(x) // abs(y)
    return q if (x < 0) == (y < 0) else -q


def convert_to_wad(v, dec):
    return v if dec == 18 else v * 10 ** (18 - dec)


def wad_to_asset(v, dec):
    return v if dec == 18 else division(v, 10 ** (18 - dec))


def try_int(to, data, block, frm=None):
    p = {"to": to, "data": data}
    if frm:
        p["from"] = frm
    try:
        return nav.rpc("eth_call", [p, hex(block)]), None
    except RuntimeError as e:
        return None, str(e)[:140]


def cfg_legacy(asset, block):
    raw = call(LEGACY_SERVICE, sel("getAmmPoolServiceConfiguration(address)") + addr_word(asset), block)
    w = words(raw)
    return {
        "asset": "0x" + w[0][24:], "decimals": int(w[1], 16), "ipToken": "0x" + w[2][24:],
        "ammStorage": "0x" + w[3][24:], "ammTreasury": "0x" + w[4][24:],
        "assetManagement": "0x" + w[5][24:], "redeemFeeRate": int(w[6], 16),
        "redeemLpMaxCollateralRatio": int(w[7], 16),
    }


def cfg_basev1(service, asset, block):
    out = {"asset": asset}
    out["ipToken"] = "0x" + as_int(call(service, sel("ipToken()"), block)).to_bytes(20, "big").hex()
    out["ammTreasury"] = "0x" + as_int(call(service, sel("ammTreasury()"), block)).to_bytes(20, "big").hex()
    out["ammStorage"] = "0x" + as_int(call(service, sel("ammStorage()"), block)).to_bytes(20, "big").hex()
    out["assetManagement"] = "0x" + as_int(call(service, sel("ammAssetManagement()"), block)).to_bytes(20, "big").hex()
    out["decimals"] = as_int(call(asset, sel("decimals()"), block))
    out["redeemFeeRate"] = as_int(call(service, sel("redeemFeeRate()"), block))
    out["service"] = service
    return out


def bracket_withdraw(vault, treasury, block, hi, steps=90):
    """largest withdraw(amount) from=treasury that does not revert (steps > log2(hi))."""
    lo = 1
    r, err = try_int(vault, sel("withdraw(uint256,address,address)") + word(lo) +
                     addr_word(treasury) + addr_word(treasury), block, treasury)
    lo_ok = err is None
    r, err = try_int(vault, sel("withdraw(uint256,address,address)") + word(hi) +
                     addr_word(treasury) + addr_word(treasury), block, treasury)
    hi_err = err
    if hi_err is None:
        return None, lo_ok, hi_err
    L, H = lo, hi
    n = 0
    while H - L > 1 and n < steps:
        M = (L + H) // 2
        _, e = try_int(vault, sel("withdraw(uint256,address,address)") + word(M) +
                       addr_word(treasury) + addr_word(treasury), block, treasury)
        if e:
            H = M
        else:
            L = M
        n += 1
    return (L, H, n), lo_ok, hi_err


def main():
    block = int(sys.argv[1]) if len(sys.argv) > 1 else int(nav.rpc("eth_blockNumber", []), 16)
    print(f"# am-leg-accounting pin={block} ({hex(block)}) rpc={RPC}")
    pools = {}
    for name in LEGACY:
        pools[name] = cfg_legacy(ASSETS[name], block)
    pools["stETH"] = cfg_basev1(STETH_SERVICE, ASSETS["stETH"], block)

    print("\n## A. accounting identity: rate == division((lp + convertToWad(maxWithdraw) - vault)*1e18, supply)")
    for name, c in pools.items():
        dec = c["decimals"]
        raw_bal = [int(x, 16) for x in words(call(c["ammStorage"], sel("getBalance()"), block))]
        if name in LEGACY:
            # AmmTypes.AmmBalancesMemory: (totalCollateralPayFixed, totalCollateralReceiveFixed, liquidityPool, vault)
            st = raw_bal[:4]
            cpf, crf, lp_st, vault_st = st
        else:
            # AmmTypesBaseV1.Balance: (cpf, crf, iporPublicationFee, treasury, totalLiquidationDepositBalance)
            st = raw_bal[:5]
            cpf, crf = st[0], st[1]
        tre, am, ipt = c["ammTreasury"], c["assetManagement"], c["ipToken"]
        fl = as_int(call(c["asset"], sel("balanceOf(address)") + addr_word(tre), block))
        shares = as_int(call(am, sel("balanceOf(address)") + addr_word(tre), block))
        mw = as_int(call(am, sel("maxWithdraw(address)") + addr_word(tre), block))
        nv = as_int(call(am, sel("convertToAssets(uint256)") + word(shares), block))
        idle = as_int(call(c["asset"], sel("balanceOf(address)") + addr_word(am), block))
        supply = as_int(call(ipt, sel("totalSupply()"), block))
        soap_ind = [int(x, 16) for x in words(call(c["ammStorage"], sel("getSoapIndicators()"), block))]
        soap_amounts_zero = all(x == 0 for x in soap_ind[:4] + soap_ind[5:9])
        lens_rate = as_int(call(ROUTER, sel("getIpTokenExchangeRate(address)") + addr_word(c["asset"]), block))
        mw_wad = convert_to_wad(mw, dec)
        if name in LEGACY:
            lp_acc = lp_st + mw_wad - vault_st
            lp_src = "storage.liquidityPool + maxWithdraw_wad - storage.vault"
        else:
            lp_tre = as_int(call(tre, sel("getLiquidityPoolBalance()"), block))
            lp_acc = lp_tre
            lp_src = "AmmTreasuryBaseV2.getLiquidityPoolBalance()"
            print(f"   [BaseV1] treasury.getLiquidityPoolBalance = {lp_tre}")
            print(f"      model float + maxWithdraw - cpf - crf - pubFee - treasury - liqDeposit = "
                  f"{fl + mw_wad - sum(st)}   residual = {lp_tre - (fl + mw_wad - sum(st))}")
        rate_pred = division(lp_acc * 10 ** 18, supply) if supply else 0
        print(f"== {name} dec={dec} {c['ipToken']} treasury={tre}")
        print(f"   float={fl}  maxWithdraw={mw}  convertToAssets={nv}  maxWithdraw-NAV={mw - nv}")
        print(f"   idle={idle}  am.supply={supply}")
        print(f"   storage.getBalance raw = {st}")
        print(f"   soap indicators all-zero={soap_amounts_zero}  raw={soap_ind}")
        print(f"   accruedLP = {lp_acc}   [{lp_src}]")
        print(f"   rate_pred = {rate_pred}")
        print(f"   rate_lens = {lens_rate}   MATCH={rate_pred == lens_rate}  "
              f"delta={rate_pred - lens_rate}")
        c.update(dict(float=fl, mw=mw, nav=nv, idle=idle, supply=supply,
                      lp_acc=lp_acc, rate=rate_pred, dec=dec))

    print("\n## B. AM instant-withdraw bound at this pin (withdraw() from=treasury)")
    for name, c in pools.items():
        am, tre, asset, dec = c["assetManagement"], c["ammTreasury"], c["asset"], c["dec"]
        hi = c["mw"] if c["mw"] > 0 else 1
        res, lo_ok, hi_err = bracket_withdraw(am, tre, block, hi)
        c["bound"] = res[0] if isinstance(res, tuple) else None
        print(f"== {name} vault={am}")
        print(f"   maxWithdraw(treasury) = {c['mw']}   idle = {c['idle']}")
        print(f"   withdraw(1) from=treasury -> {'OK' if lo_ok else 'REVERT (bound invalid)'}")
        if isinstance(res, tuple):
            L, H, n = res
            print(f"   largest OK withdraw = {L}   first reverting = {H}   steps={n}")
            print(f"   bound - idle = {L - c['idle']}   bound/maxWithdraw = {L / c['mw'] if c['mw'] else 0:.6f}")
        else:
            c["bound"] = c["mw"]
            print(f"   withdraw(maxWithdraw) -> OK: no instant wall at this pin, bound := maxWithdraw")
        if name == "stETH":
            fee = as_int(call("0xad88f84c152f9a65f71472235f9e8f3f63abee79", sel("getWithdrawFee()"), block))
            pred = -(-c["idle"] * 10 ** 18 // (10 ** 18 - fee))
            print(f"   WithdrawManager.getWithdrawFee = {fee}   ceil(idle/(1-fee)) = {pred}   "
                  f"measured bound - model = {c['bound'] - pred}")

    print("\n## C. redeem ceiling: op such that the rebalance withdraw R stays <= AM bound")
    for name in list(LEGACY) + ["stETH"]:
        c = pools[name]
        dec = c["dec"]
        p = [int(x, 16) for x in words(call(ROUTER, sel("getAmmPoolsParams(address)") + addr_word(c["asset"]), block))]
        max_lp, threshold, ratio = p[0], p[1], p[2]
        mult = 1000 if name in LEGACY else as_int(call(c["service"], sel("autoRebalanceThresholdMultiplier()"), block))
        thr_wad = threshold * 10 ** 18 * mult
        ratio_wad = ratio * 10 ** 14
        fl = convert_to_wad(c["float"], dec)
        vault = convert_to_wad(c["mw"], dec)
        total = fl + vault
        bound = convert_to_wad(c["bound"], dec)

        def rebalance(op):
            if not (op > fl or (thr_wad > 0 and op >= thr_wad)):
                return 0
            r = division_int((total - op) * (10 ** 18 - ratio_wad), 10 ** 18) - vault
            return 0 if r >= 0 else convert_to_wad(wad_to_asset(-r, dec), dec)

        lo, hi = min(fl, total - 1), total - 1
        if rebalance(hi) <= bound:
            op_max = hi
        else:
            while hi - lo > 10 ** (18 - dec):
                mid = (lo + hi) // 2
                if rebalance(mid) <= bound:
                    lo = mid
                else:
                    hi = mid
            op_max = lo
        gate = "float+vault > op" if name in LEGACY else "no float gate (rebalance covers payout)"
        print(f"== {name}: params(maxLP={max_lp}, threshold={threshold}, mult={mult} -> thr_wad={thr_wad}, ratio={ratio})")
        print(f"   float_wad={fl} vault_wad={vault} total_wad={total} AM bound={bound} [{gate}]")
        print(f"   R(op=float_wad+1)  = {rebalance(fl + 1)}")
        print(f"   R(op=5,000e18)     = {rebalance(5000 * 10 ** 18)}")
        print(f"   largest redeem op  = {op_max} wad ({op_max / 10 ** 18:.6f} {name})")
        print(f"   pool LP balance    = {c['lp_acc']} wad ({c['lp_acc'] / 10 ** 18:.6f} {name})")
        print(f"   ceiling / LP balance = {op_max / c['lp_acc']:.6f}")
        step = 10 ** 18 if dec == 18 else 10 ** 12
        for label, op in (("at ceiling", op_max), ("ceiling + 1 unit", op_max + step)):
            R = rebalance(op)
            _, e1 = try_int(c["ammTreasury"], sel("withdrawFromAssetManagementInternal(uint256)") + word(R),
                            block, ROUTER)
            print(f"   [{label}] op={op} -> R={R} wad ({R / 10 ** 18:.6f} {name})")
            print(f"      treasury.withdrawFromAssetManagementInternal(R) from=router -> "
                  f"{'OK' if e1 is None else 'REVERT ' + e1}")
        c["op_max"] = op_max



if __name__ == "__main__":
    main()
