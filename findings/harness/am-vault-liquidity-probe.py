#!/usr/bin/env python3
"""S24 / M-075: can the AM vault actually pay the NAV that maxWithdraw reports?

Read-only: eth_call only, msg.sender impersonated via the `from` field. No transaction.

AmmPoolsService._redeem -> _rebalanceIfNeededBeforeRedeem ->
AmmTreasury.withdrawFromAssetManagementInternal -> IERC4626(am).withdraw(assets, treasury, treasury).
The pool prices its AM leg at maxWithdraw(treasury), which at pin 26,705,066 equals the full
share NAV (90,543.906925 USDC) while the vault holds only 11,263.206058 USDC of idle asset.
This probe asks the vault itself to pay increasing amounts, `from` = the treasury (the share owner),
so it measures the real instant-liquidity limit of the redeem leg.

usage: python3 am-vault-liquidity-probe.py [block]
"""
import importlib.util, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("nav", os.path.join(HERE, "pools-am-nav-probe.py"))
nav = importlib.util.module_from_spec(spec)
spec.loader.exec_module(nav)

AM = {"USDC": ("0x43Ee0243eA8CF02f7087d8B16C8D2007CC9c7cA2",
               "0x137000352B4ed784e8fa8815d225c713AB2e7Dc9", 6, nav.USDC),
      "USDT": ("0xAbAb980f0eCB232D52f422C6B68D25C3d0c18E3e",
               "0x28BC58e600eF718B9E97d294098abecb8c96b687", 6, nav.USDT)}


def main():
    block = int(sys.argv[1]) if len(sys.argv) > 1 else int(nav.rpc("eth_blockNumber", []), 16)
    print(f"# block={block} rpc={nav.RPC}  (eth_call only, from=treasury, no tx)")
    wsel = nav.sel("withdraw(uint256,address,address)")
    for name, (am, tre, dec, asset) in AM.items():
        idle = int(nav.call(asset, nav.sel("balanceOf(address)") + nav.addr_word(am), block), 16)
        mw = int(nav.call(am, nav.sel("maxWithdraw(address)") + nav.addr_word(tre), block), 16)
        print(f"\n== {name} am={am} treasury={tre}")
        print(f"   vault idle {name} = {idle} ({idle/10**dec:.6f})")
        print(f"   maxWithdraw(treasury) = {mw} ({mw/10**dec:.6f})")
        for amt in (10 ** dec, 5_000 * 10 ** dec, 10_000 * 10 ** dec,
                    11_000 * 10 ** dec, idle, idle + 1, 20_000 * 10 ** dec, mw):
            if amt > mw:
                print(f"   withdraw({amt/10**dec:>12.6f})  -> skipped (above maxWithdraw)")
                continue
            data = wsel + nav.word(amt) + nav.addr_word(tre) + nav.addr_word(tre)
            try:
                ret = nav.rpc("eth_call", [{"from": tre, "to": am, "data": data}, hex(block)])
                print(f"   withdraw({amt/10**dec:>12.6f})  -> OK ret={ret[:66]} (shares burned)")
            except RuntimeError as e:
                print(f"   withdraw({amt/10**dec:>12.6f})  -> REVERT {str(e)[:160]}")


if __name__ == "__main__":
    main()
