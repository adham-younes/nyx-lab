#!/usr/bin/env python3
"""s123: falsify or keep S149/M-542 - did the Morpho position move CAUSE the USDC wall flip?

S149 measured two facts in the SAME block (26,754,742): the vault's USDC idle rose by exactly
+63,888 wei and the lane flipped mw-payable -> WALL-CLOSED (last payable 26,754,741).
Co-location is not cause.  This probe reads the venue the tx actually touched.

The Morpho market ids are taken from the tx's OWN logs (OBSERVED, not derived):
tx 0x94a82f77..ed61, block 26,754,742, 13 logs, four of them from Morpho Blue 0xbbbb..ffcb:
  LOG[1] t0=0x9d9bd501.. id=0x3a85e619..ccfee49   LOG[2] t0=0xa56fc0ad.. id=0x3a85e619..ccfee49
  LOG[7] t0=0x9d9bd501.. id=0x64d65c9a..83fcc64   LOG[8] t0=0xedf88704.. id=0x64d65c9a..83fcc64
Two DIFFERENT ids => the exit leg and the enter leg are different markets (S147/M-530 called it a
single-market "refresh"; this probe tests what the ids say).

Trap this probe was written around: MorphoSupplyFuse.MARKET_ID() returns 14, which is the VAULT's
substrate index (S148 id set {1,11,14}), NOT a Morpho bytes32 id.  Passing 14 to Morpho.market()
returns a well-formed all-zero struct - a silent fake measurement.

Per pin, per market:
  tsa/tss/tba/tbs/lastUpdate/fee   Morpho.market(id)
  pos_shares                       Morpho.position(id, vault).supplyShares
  pos_assets   = floor(pos_shares * tsa / tss)
  market_idle  = tsa - tba         what a redeemer can actually pull from that market
Vault per pin:
  idle, mw, nav, shares, totalAssets, taim14 (vault.totalAssetsInMarket(14))
  ok(mw) + the revert string (a mode flip without its reason is not a measurement)

Read-only: eth_call / eth_getTransactionReceipt only. No transaction, no fork, no gate op.
usage: RPC=https://eth.drpc.org python3 findings/harness/usdc-wall-morpho-cause.py [block ...]
       default pins: 26754740 26754741 26754742 26754743
"""
import importlib.util
import os
import sys
import time

_here = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("nav", os.path.join(_here, "pools-am-nav-probe.py"))
nav = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(nav)
sel, call, as_int, word, addr_word, words = nav.sel, nav.call, nav.as_int, nav.word, nav.addr_word, nav.words
nav.RPC = os.environ.get("RPC", "https://eth.drpc.org")

VAULT = "0x43Ee0243eA8CF02f7087d8B16C8D2007CC9c7cA2"
TREASURY = "0x137000352B4ed784e8fa8815d225c713AB2e7Dc9"
USDC = "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48"
WITHDRAW_MANAGER = "0xad88f84c152f9a65f71472235f9e8f3f63abee79"
MORPHO = "0xbbbbbbbbbb9cc5e90e3b3af64bdaf62c37eeffcb"
SUBSTRATE_ID = 14                                   # the vault's own market index (S148), NOT a Morpho id
MARKETS = {
    "A_exit": "0x3a85e619751152991742810df6ec69ce473daef99e28a64ab2340d7b7ccfee49",
    "B_enter": "0x64d65c9a2d91c36d56fbc42d69e979335320169b3df63bf92789e2c8883fcc64",
}
TX = "0x94a82f778f8a8f51b9d060e16938cd07a338dd31cb9f2df3e5de63d4a6ffed61"
WAD = 10 ** 18
DEFAULT_PINS = [26754740, 26754741, 26754742, 26754743]


def try_withdraw(amount, block):
    data = sel("withdraw(uint256,address,address)") + word(amount) + addr_word(TREASURY) + addr_word(TREASURY)
    try:
        nav.rpc("eth_call", [{"from": TREASURY, "to": VAULT, "data": data}, hex(block)])
        return True, ""
    except RuntimeError as e:
        return False, str(e).replace("\n", " ")[:180]


def probe(block):
    r = {"block": block}
    r["fee"] = as_int(call(WITHDRAW_MANAGER, sel("getWithdrawFee()"), block))
    r["idle"] = as_int(call(USDC, sel("balanceOf(address)") + addr_word(VAULT), block))
    r["mw"] = as_int(call(VAULT, sel("maxWithdraw(address)") + addr_word(TREASURY), block))
    r["shares"] = as_int(call(VAULT, sel("balanceOf(address)") + addr_word(TREASURY), block))
    r["nav"] = as_int(call(VAULT, sel("convertToAssets(uint256)") + word(r["shares"]), block))
    r["total_assets"] = as_int(call(VAULT, sel("totalAssets()"), block))
    r["taim14"] = as_int(call(VAULT, sel("totalAssetsInMarket(uint256)") + word(SUBSTRATE_ID), block))
    r["payable"], r["revert"] = try_withdraw(r["mw"], block) if r["mw"] else (True, "")
    r["mode"] = "mw-payable" if r["payable"] else "WALL-CLOSED"
    r["markets"] = {}
    for name, mid in MARKETS.items():
        m = words(call(MORPHO, sel("market(bytes32)") + mid[2:], block))
        tsa, tss, tba, tbs, lu, mfee = (int(x, 16) for x in m[:6])
        p = words(call(MORPHO, sel("position(bytes32,address)") + mid[2:] + addr_word(VAULT), block))
        ps = int(p[0], 16)
        r["markets"][name] = {
            "tsa": tsa, "tss": tss, "tba": tba, "tbs": tbs, "last_update": lu, "mfee": mfee,
            "pos_shares": ps,
            "pos_assets": ps * tsa // tss if tss else 0,
            "market_idle": tsa - tba,
        }
    return r


def main():
    pins = [int(a) for a in sys.argv[1:]] or DEFAULT_PINS
    print(f"# usdc-wall-morpho-cause pins={pins} rpc={nav.RPC}")
    print(f"# vault={VAULT} treasury={TREASURY} morpho={MORPHO} substrate={SUBSTRATE_ID}")
    print(f"# markets from tx {TX}: " + ", ".join(f"{k}={v}" for k, v in MARKETS.items()))
    rows = []
    for b in pins:
        r = probe(b)
        rows.append(r)
        print("# ---")
        print(f"{r['block']} mode={r['mode']:<11} idle={r['idle']:,} mw={r['mw']:,} nav={r['nav']:,} "
              f"taim14={r['taim14']:,} fee={r['fee']}" + (f" revert={r['revert']}" if r["revert"] else ""))
        for name, m in r["markets"].items():
            print(f"    {name} tsa={m['tsa']:,} tss={m['tss']:,} tba={m['tba']:,} tbs={m['tbs']:,} "
                  f"lastUpdate={m['last_update']} mfee={m['mfee']}")
            print(f"    {name} pos_shares={m['pos_shares']:,} pos_assets={m['pos_assets']:,} "
                  f"market_idle={m['market_idle']:,}")
        time.sleep(0.4)

    print("\n# DELTAS (consecutive pins)")
    for a, b in zip(rows, rows[1:]):
        print(f"  {a['block']}->{b['block']} flip={a['mode']}->{b['mode']} "
              f"d_idle={b['idle'] - a['idle']:+,} d_mw={b['mw'] - a['mw']:+,} "
              f"d_taim14={b['taim14'] - a['taim14']:+,} d_totalAssets={b['total_assets'] - a['total_assets']:+,}")
        for name in MARKETS:
            x, y = a["markets"][name], b["markets"][name]
            print(f"    {name} d_market_idle={y['market_idle'] - x['market_idle']:+,} "
                  f"d_tsa={y['tsa'] - x['tsa']:+,} d_tba={y['tba'] - x['tba']:+,} "
                  f"d_pos_shares={y['pos_shares'] - x['pos_shares']:+,} "
                  f"d_pos_assets={y['pos_assets'] - x['pos_assets']:+,} lastUpdate={y['last_update']}")

    print("\n# PAYABILITY LADDER (is the wall real liquidity, or maxWithdraw rounding?)")
    for r in rows:
        b = r["block"]
        print(f"  {b} mw={r['mw']:,} mode={r['mode']}")
        for delta in (0, 1, 2, 10, 100, 1000, 10000, 63888):
            amt = r["mw"] - delta
            if amt <= 0:
                continue
            ok, err = try_withdraw(amt, b)
            print(f"    mw-{delta:<6} = {amt:,} payable={int(ok)}" + (f" err={err}" if not ok else ""))
        ok, err = try_withdraw(r["mw"] // 2, b)
        print(f"    mw//2      = {r['mw'] // 2:,} payable={int(ok)}" + (f" err={err}" if not ok else ""))

    print("\n# ABSOLUTE LADDER (USDC 6-dec amounts; finds the sourcing boundary, not the share cap)")
    amts = [1_000_000, 10_000_000, 1_000_000_000, 5_000_000_000, 11_000_000_000,
            11_269_727_707, 12_000_000_000, 20_000_000_000]
    for r in rows:
        print(f"  {r['block']} idle={r['idle']:,} mode={r['mode']}")
        for a in amts:
            ok, err = try_withdraw(a, r["block"])
            print(f"    {a:>15,} payable={int(ok)}" + (f" err={err[:70]}" if not ok else ""))

    print("\n# VERDICT LINES")
    for a, b in zip(rows, rows[1:]):
        if a["mode"] == b["mode"]:
            print(f"  {b['block']} no mode change ({b['mode']})")
            continue
        touched = [n for n in MARKETS
                   if a["markets"][n]["market_idle"] != b["markets"][n]["market_idle"]
                   or a["markets"][n]["pos_shares"] != b["markets"][n]["pos_shares"]
                   or a["markets"][n]["last_update"] == b["block"]]
        moved = sum(abs(b["markets"][n]["market_idle"] - a["markets"][n]["market_idle"]) for n in MARKETS)
        print(f"  {a['block']}->{b['block']} flip {a['mode']}->{b['mode']} markets_touched={touched or 'NONE'} "
              f"sum|d_market_idle|={moved:,} d_idle={b['idle'] - a['idle']:+,} "
              f"d_mw={b['mw'] - a['mw']:+,} revert_now={b['revert'] or '-'}")


if __name__ == "__main__":
    main()
