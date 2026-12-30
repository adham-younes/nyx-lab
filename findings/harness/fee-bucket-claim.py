#!/usr/bin/env python3
"""s80 / S107: the protocol fee buckets - what is booked, what is claimable, and which limit binds.

Every in-scope AmmTreasury excludes the protocol's own fee buckets from the LP claim

    LP = wad(float) + wad(AM.maxWithdraw(treasury)) - collatPF - collatRF
         - iporPublicationFee - treasuryBucket - liqDeposits            (AmmTreasuryBaseV2.sol:85-97)

and the claim path is `AmmGovernanceServiceBaseV1.transferToTreasury` / `transferToCharlieTreasury`
(delegatecalled by the router; source pulled from Sourcify in the same tick):

    require(msg.sender == ammPoolsTreasuryManager | ammCharlieTreasuryManager)
    amount = convertWadToAssetDecimals(wadInput, decimals)          // floor to asset decimals
    IAmmStorage(...).updateStorageWhen{TransferToTreasury|...CharlieTreasury}Internal(wad(amount))
    IERC20(asset).safeTransferFrom(ammTreasury, poolsTreasury | charlieTreasury, amount)

So each path has TWO independent limits - the BOOK (the bucket the mutator debits; reverts
BALANCE_EXCEEDED when exceeded) and the CASH (the treasury balance the transferFrom can pull; Lido
reverts BALANCE_EXCEEDED on shares). This probe measures both at one pin, predicts the smaller, and
verifies it at bound-1 / bound / bound+1 from the configured role holder (eth_call only, nothing is
broadcast). It also explains the stETH +1 wei as Lido share rounding.

    RPC=https://eth.drpc.org python3 findings/harness/fee-bucket-claim.py [block]
"""
import importlib.util
import os
import sys

_here = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("nav", os.path.join(_here, "pools-am-nav-probe.py"))
nav = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(nav)

sel, rpc, words, word, addr_word, as_int = (
    nav.sel, nav.rpc, nav.words, nav.word, nav.addr_word, nav.as_int)
RPC = os.environ.get("RPC", nav.RPC)
nav.RPC = RPC

ROUTER = "0x16d104009964e694761C0bf09d7Be49B7E3C26fd"
DEAD = "0x000000000000000000000000000000000000dEaD"
STETH = "0xae7ab96520DE3A18E5e111B5EaAb095312D7fE84"

# getBalance()/getExtendedBalance() have DIFFERENT layouts per build (rule 54):
#   AmmStorageBaseV1  getBalance()         -> [collatPF, collatRF, iporPublicationFee, treasuryBucket, liqDeposits]
#   legacy AmmStorage getExtendedBalance() -> [collatPF, collatRF, storedLP, storedVault, iporPublicationFee, treasury]
POOLS = {
    "stETH": dict(asset="0xae7ab96520DE3A18E5e111B5EaAb095312D7fE84", dec=18, basev1=True,
                  treasury="0x63395EDAF74a80aa1155dB7Cd9BBA976a88DeE4E",
                  storage="0x08a8Ec037DF2e54194B397cd7c761631440197c6"),   # out-of-scope read
    "weETH": dict(asset="0xCd5fE23C85820F7B72D0926FC9b05b43E359b7ee", dec=18, basev1=True,
                  treasury="0xcC2fF2D38666723ea56c122097F6215B90d74196",
                  storage="0x77Fe3a8E8d1d73Df54Ca07674Bf1bD6C5841e3b5"),
    "USDC": dict(asset="0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48", dec=6, basev1=False,
                 treasury="0x137000352B4ed784e8fa8815d225c713AB2e7Dc9",
                 storage="0xB3d1c1aB4D30800162da40eb18B3024154924ba5"),
    "USDT": dict(asset="0xdAC17F958D2ee523a2206206994597C13D831ec7", dec=6, basev1=False,
                 treasury="0x28BC58e600eF718B9E97d294098abecb8c96b687",
                 storage="0x364f116352EB95033D73822bA81257B8c1f5B1CE"),
}

GOV = "0x6e8b13c4"           # getAmmGovernancePoolConfiguration(address)
TREASURY_FEE = "0x9dd267e6"  # transferToTreasury(address,uint256)
CHARLIE_FEE = "0xdb3454ea"   # transferToCharlieTreasury(address,uint256)
GET_BAL = "0x12065fe0"       # AmmStorageBaseV1.getBalance()
EXT_BAL = "0x6e42887e"       # legacy AmmStorage.getExtendedBalance()


def try_call(to, data, blk, frm=None):
    try:
        return True, rpc("eth_call", [{"from": frm or DEAD, "to": to, "data": data}, hex(blk)])
    except Exception as e:                                   # noqa: BLE001
        return False, str(e)


def decode_err_data(d):
    d = d.strip("'\" ")
    if d.startswith("0x08c379a0") and len(d) > 200:
        h = d[10:]
        ln = int(h[64:128], 16)
        return bytes.fromhex(h[128:128 + ln * 2]).decode(errors="replace")
    return "empty" if d in ("0x", "") else d[:40]


def revert_text(err):
    t = str(err)
    msg = ""
    if "'message':" in t:
        msg = t.split("'message':", 1)[1].lstrip(" '").split("'")[0]
    if "'data':" in t:
        msg += " | " + decode_err_data(t.split("'data':", 1)[1].strip().strip("}").lstrip(" '"))
    return msg[:160] or t[:160]


def buckets(p, blk):
    if p["basev1"]:
        ok, ret = try_call(p["storage"], GET_BAL, blk)
        w = [int(x, 16) for x in words(ret)] if ok else []
        cpf, crf, pub, treas, liq = (w + [0] * 5)[:5]
        return dict(collatPF=cpf, collatRF=crf, pubFee=pub, treasury=treas, liqDeposits=liq, storedLP=None)
    ok, ret = try_call(p["storage"], EXT_BAL, blk)
    w = [int(x, 16) for x in words(ret)] if ok else []
    cpf, crf, lp, vault, pub, treas = (w + [0] * 6)[:6]
    return dict(collatPF=cpf, collatRF=crf, pubFee=pub, treasury=treas, liqDeposits=0, storedLP=lp)


def claim(asset, selector, blk, frm, amount):
    ok, res = try_call(ROUTER, selector + addr_word(asset) + word(amount), blk, frm)
    return ok, res


def main():
    blk = int(sys.argv[1]) if len(sys.argv) > 1 else int(rpc("eth_blockNumber", []), 16)
    print(f"# fee-bucket-claim rpc={RPC} block={blk} ({hex(blk)})")

    print("\n## A. per-asset governance config (role holders)  [router.getAmmGovernancePoolConfiguration]")
    roles = {}
    for name, p in POOLS.items():
        ok, ret = try_call(ROUTER, GOV + addr_word(p["asset"]), blk)
        if not ok:
            print(f"   {name:6s} REVERT {revert_text(ret)}")
            continue
        a = ["0x" + x[-40:] for x in words(ret)]
        roles[name] = dict(pools_treasury=a[5], manager=a[6], charlie=a[7], charlie_mgr=a[8])
        print(f"   {name:6s} poolsTreasury={a[5]} poolsTreasuryManager={a[6]}")
        print(f"          charlieTreasury={a[7]} charlieTreasuryManager={a[8]}")

    print("\n## B. booked buckets, cash cover, and the binding bound (wad)")
    for name, p in POOLS.items():
        dec = 10 ** p["dec"]
        fl = as_int(rpc("eth_call", [{"to": p["asset"],
                                      "data": sel("balanceOf(address)") + addr_word(p["treasury"])}, hex(blk)]))
        b = buckets(p, blk)
        r = roles.get(name)
        q = 10 ** (18 - p["dec"])          # wad units per asset unit (1 for 18dp, 1e12 for 6dp)
        cash_units = fl                     # fl is already in asset units
        claim_tot = b["pubFee"] + b["treasury"]
        print(f"   {name:6s} float={fl} ({fl/dec:.9f}) cash_units={cash_units}"
              f" collatPF={b['collatPF']} collatRF={b['collatRF']}"
              + (f" storedLP={b['storedLP']}" if b["storedLP"] is not None else ""))
        print(f"          pubFee={b['pubFee']} ({b['pubFee']/1e18:.9f} wad)"
              f" treasury={b['treasury']} ({b['treasury']/1e18:.9f} wad) liqDeposits={b['liqDeposits']}")
        if claim_tot:
            print(f"          claim(pub+treasury)={claim_tot} wad ({claim_tot/1e18:.9f} tokens)"
                  f"  cash_cover={fl*10**(18-p['dec'])/claim_tot:.6f}x")
        if not r:
            continue
        for label, selector, frm, book in (
                ("toTreasury", TREASURY_FEE, r["manager"], b["treasury"]),
                ("toCharlie", CHARLIE_FEE, r["charlie_mgr"], b["pubFee"])):
            # predicted bound = smaller of the two limits, in the WAD-INPUT space.
            # convertWadToAssetDecimals rounds HALF-UP (IporMath.division): a wad input x debits
            # round_half_up(x/q) asset units, so the largest x that stays <= a limit L is
            # L*q + q/2 - 1 (identity for q=1).  The raw book/cash are NOT the boundary.
            half = q // 2
            book_wad = (book // q) * q + half - 1 if q > 1 else book
            cash_wad_max = cash_units * q + half - 1 if q > 1 else cash_units
            pred_wad = min(book_wad, cash_wad_max)
            bound = "BOOK" if book_wad <= cash_wad_max else "CASH"
            pred_units = pred_wad // q
            probes = [max(pred_wad - 1, 0), pred_wad, pred_wad + 1]
            print(f"          {label:9s} bound={bound} max_wad={pred_wad} ({pred_units} units)"
                  f" [book={book} cash_wad_max={cash_wad_max}]")
            outs = []
            for a in probes:
                ok, res = claim(p["asset"], selector, blk, frm, a)
                outs.append(f"{a}={'OK' if ok else 'REVERT' + '(' + revert_text(res) + ')'}")
            ctrl_ok, ctrl = claim(p["asset"], selector, blk, DEAD, 10 ** 12)
            print(f"                    from {frm}: " + " | ".join(outs))
            print(f"                    EOA control(1e12 wad)={'OK' if ctrl_ok else revert_text(ctrl)}")

    print("\n## C. the stETH cash edge is Lido share rounding (balances are shares, not wei)")
    tr = POOLS["stETH"]["treasury"]
    fl = as_int(rpc("eth_call", [{"to": STETH, "data": sel("balanceOf(address)") + addr_word(tr)}, hex(blk)]))
    sh = as_int(rpc("eth_call", [{"to": STETH, "data": sel("sharesOf(address)") + addr_word(tr)}, hex(blk)]))
    print(f"   stETH.balanceOf(treasury)={fl}   sharesOf(treasury)={sh}")
    for d in (0, 1, 2):
        s = as_int(rpc("eth_call", [{"to": STETH, "data": sel("getSharesByPooledEth(uint256)")
                                     + word(fl + d)}, hex(blk)]))
        print(f"   getSharesByPooledEth(balance{d:+d})={s} -> "
              f"sharesNeeded-held={s - sh:+d} -> {'transferable' if s <= sh else 'BALANCE_EXCEEDED'}")


if __name__ == "__main__":
    main()
