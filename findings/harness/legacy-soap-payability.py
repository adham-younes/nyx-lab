#!/usr/bin/env python3
"""S82 / s55: at the worst legacy overpay close (19,468,269, +5,350 ppm), is the SOAP
receivable convertible to CASH by an existing LP?

The lens marks N = GLPB - soap into the redeem rate, so a redeemer is paid N/supply per
share while the treasury only holds GLPB/supply of balance. The premium is only real if
the treasury can actually deliver it: AmmPoolsService._redeem pays from
`treasury float + AM maxWithdraw`, so cash = asset.balanceOf(treasury) + maxWithdraw(treasury).

Read-only: eth_call only. Reuses the ABDK-quad port from legacy-numerator-soap.py.

  python3 legacy-soap-payability.py <blk> [<blk> ...]
"""
import importlib.util
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("soapmod", os.path.join(HERE, "legacy-numerator-soap.py"))
soapmod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(soapmod)
sel, call, words = soapmod.sel, soapmod.call, soapmod.words

TRE = soapmod.ST_TRE
STETH = soapmod.STETH
IPSTETH = soapmod.IPSTETH


def as_int(raw, blk):
    w = words(raw, 1)
    return w[0] if w else None


def w(x):
    return f"{x:064x}"


def aw(a):
    return a.lower()[2:].rjust(64, "0")


def probe(blk, am):
    m = soapmod.measure(blk)
    glpb, soap, n, supply = m["glpb"], m["soap"], m["n"], m["supply"]
    rate_lens = m["lens_rate"]
    rate_port = m["rate"]
    float_ = as_int(call(STETH, sel("balanceOf(address)") + aw(TRE), blk), blk)
    shares = as_int(call(am, sel("balanceOf(address)") + aw(TRE), blk), blk)
    mw = as_int(call(am, sel("maxWithdraw(address)") + aw(TRE), blk), blk)
    nav = None
    if shares is not None:
        nav = as_int(call(am, sel("convertToAssets(uint256)") + w(shares), blk), blk)
    ta = as_int(call(am, sel("totalAssets()"), blk), blk)
    am_idle = as_int(call(STETH, sel("balanceOf(address)") + aw(am), blk), blk)
    print(f"blk {blk} am={am}")
    print(f"   book={m['book']} glpb={glpb} soap={soap} N={n} supply={supply}")
    print(f"   rate_port={rate_port} rate_lens={rate_lens}")
    print(f"   treasury float={float_}  am.balanceOf(treasury) shares={shares}")
    print(f"   am.maxWithdraw(treasury)={mw}  am.convertToAssets(shares)={nav}  am.totalAssets={ta}")
    print(f"   am idle stETH={am_idle}")
    if float_ is None or mw is None:
        print("   CASH: UNMEASURABLE (a getter reverted)")
        return
    cash = float_ + mw
    premium = n - glpb                      # = -soap > 0 when the lens overpays
    fee_ppm = 5_000
    prem_ppm = premium * 10 ** 6 // n if n else 0
    print(f"   CASH = float + maxWithdraw = {cash} ({cash / 1e18:.6f} stETH)")
    print(f"   SOAP receivable premium (N-GLPB) = {premium} ({premium / 1e18:.6f} stETH) = {prem_ppm} ppm of N")
    print(f"   cash covers premium: {cash >= premium}   (cash/premium = {cash / premium:.3f}x)")
    # max redeemable at the lens rate, and the premium captured on it
    if rate_port:
        max_assets = cash                                  # the liquidity gate
        max_gross = min(max_assets, n)                     # cannot exceed the pool's own NAV
        fee = max_gross * fee_ppm // 10 ** 6
        paid = max_gross - fee
        overpay = max_gross - max_gross * glpb // n        # value paid above the balance-backed share
        print(f"   max redeemable (cash-gated) = {max_gross} ({max_gross / 1e18:.6f} stETH)")
        print(f"   0.5% fee on it = {fee} ({fee / 1e18:.6f}); net paid {paid / 1e18:.6f}")
        print(f"   overpay captured gross = {overpay} ({overpay / 1e18:.6f}); "
              f"NET after fee = {(overpay - fee) / 1e18:.6f} stETH "
              f"({(overpay - fee) * 10 ** 6 // n if n else 0} ppm of N)")
        print(f"   treasury GLPB after full cash-out would be {glpb - max_gross} "
              f"(negative => the pool cannot pay the whole book)")


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    am = os.environ.get("NYX_AM", "0x75dc10597861b687ea1c6f955cdda0c913e2299f")
    for b in (int(x) for x in argv[1:]):
        probe(b, am)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
