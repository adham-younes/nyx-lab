#!/usr/bin/env python3
"""S74: decompose the legacy exit-gap inputs at ONE historical pin.

The era sweep (S74) read the 6-decimal lanes' lp from the router lens
`getAmmBalance(asset)` word[2], a definition M-238 established at head.  At
pre-migration pins that word never matched the mint/redeem rate, producing
huge apparent "violations".  This probe reads every input separately so the
question "is the pool insolvent, or is the lens a different generation?"
is decided by measurement, not by an assumption:

  storage   = AmmStorage.getBalance() -> (collatPF, collatRF, liquidityPool, vault)
  lp_lens   = router.getAmmBalance(asset) word[2]
  lp_claim  = storage.liquidityPool + am.maxWithdraw(treasury) - storage.vault   (wad)
  rate      = router.getIpTokenExchangeRate(asset)
  rate_st   = half_up(storage.liquidityPool * 1e18 / supply)
  rate_clm  = half_up(lp_claim * 1e18 / supply)

Read-only eth_call at a historical block (archive endpoint required).
  RPC=https://eth.drpc.org python3 legacy-era-lp-decompose.py <block>
"""
import json
import os
import sys
import urllib.request

RPC = os.environ.get("RPC", "https://eth.drpc.org")
ROUTER = "0x16d104009964e694761C0bf09d7Be49B7E3C26fd"
LANES = {
    "USDC": dict(asset="0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48", dec=6,
                 ipt="0x7c0e72f431FD69560D951e4C04A4de3657621a88",
                 store="0xB3d1c1aB4D30800162da40eb18B3024154924ba5",
                 tre="0x137000352B4ed784e8fa8815d225c713AB2e7Dc9"),
    "USDT": dict(asset="0xdAC17F958D2ee523a2206206994597C13D831ec7", dec=6,
                 ipt="0x9Bd2177027edEE300DC9F1fb88F24DB6e5e1edC6",
                 store="0x364f116352EB95033D73822bA81257B8c1f5B1CE",
                 tre="0x28BC58e600eF718B9E97d294098abecb8c96b687"),
}

from Crypto.Hash import keccak as _k


def keccak256(data: bytes) -> bytes:
    return _k.new(digest_bits=256, data=data).digest()


def sel(sig):
    return "0x" + keccak256(sig.encode()).hex()[:8]


def word(x):
    return f"{x:064x}"


def addr_word(a):
    return a[2:].lower().rjust(64, "0")


def call(to, data, blk):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "eth_call",
                       "params": [{"to": to, "data": data}, blk]}).encode()
    req = urllib.request.Request(RPC, body, {"content-type": "application/json",
                                             "user-agent": "nyx-readonly/1.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        res = json.load(r)
    if "result" not in res:
        raise RuntimeError(json.dumps(res.get("error")))
    return res["result"]


def getcode(to, blk):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "eth_getCode",
                       "params": [to, blk]}).encode()
    req = urllib.request.Request(RPC, body, {"content-type": "application/json",
                                             "user-agent": "nyx-readonly/1.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        res = json.load(r)
    if "result" not in res:
        raise RuntimeError(json.dumps(res.get("error")))
    return res["result"][2:]


def ai(ret):
    return int(ret, 16) if ret not in ("0x", "") else 0


def words(ret):
    h = ret[2:]
    return [h[i:i + 64] for i in range(0, len(h), 64)]


def main():
    blk = int(sys.argv[1])
    b = hex(blk)
    print(f"# block={blk} rpc={RPC}")
    for name, L in LANES.items():
        print(f"\n== {name}")
        supp = ai(call(L["ipt"], sel("totalSupply()"), b))
        cpf, crf, lp_st, vault = (int(x, 16) for x in words(call(L["store"], sel("getBalance()"), b))[:4])
        lens = words(call(ROUTER, sel("getAmmBalance(address)") + addr_word(L["asset"]), b))
        rate = ai(call(ROUTER, sel("getIpTokenExchangeRate(address)") + addr_word(L["asset"]), b))
        print(f"   supply={supp}")
        print(f"   storage.collatPF={cpf} collatRF={crf} liquidityPool={lp_st} vault={vault}")
        print(f"   lens getAmmBalance words={lens}")
        print(f"   rate={rate}")
        am = ""
        try:
            cw = words(call(L["tre"], sel("getConfiguration()"), b))
            print(f"   treasury.getConfiguration() = asset 0x{cw[0][24:]} dec {int(cw[1],16)}"
                  f" store 0x{cw[2][24:]} AM 0x{cw[3][24:]} router 0x{cw[4][24:]}"
                  f" extra={cw[5:]}")
            am = "0x" + cw[3][24:]
        except RuntimeError as e:
            print(f"   treasury.getConfiguration() -> ERR {str(e)[:80]}")
        print(f"   lens word2 == storage.liquidityPool: {int(lens[2],16) == lp_st}")
        print(f"   lens word3 == storage.vault:        {int(lens[3],16) == vault}")
        lp_claim = None
        if am:
            def soft(label, to, data):
                try:
                    v = ai(call(to, data, b))
                    print(f"   {label} = {v}")
                    return v
                except RuntimeError as e:
                    print(f"   {label} -> ERR {str(e)[:70]}")
                    return None
            print(f"   am code bytes = {len(getcode(am, b)) // 2}")
            mw = soft("am.maxWithdraw(treasury)", am, sel("maxWithdraw(address)") + addr_word(L["tre"]))
            sh = soft("am.balanceOf(treasury)", am, sel("balanceOf(address)") + addr_word(L["tre"]))
            nav = soft("am.convertToAssets(shares)", am, sel("convertToAssets(uint256)") + word(sh or 0))
            soft("am.totalAssets", am, sel("totalAssets()"))
            soft("am.totalSupply", am, sel("totalSupply()"))
            soft("am_idle asset balance", L["asset"], sel("balanceOf(address)") + addr_word(am))
            soft("treasury asset balance", L["asset"], sel("balanceOf(address)") + addr_word(L["tre"]))
            if mw is not None:
                w = 10 ** (18 - L["dec"])
                lp_claim = lp_st + mw * w - vault
        if supp:
            r_st = (lp_st * 10 ** 18 + supp // 2) // supp
            print(f"   rate vs half_up(storage.lp/supply): rate={rate} r_st={r_st} equal={rate == r_st}")
            if lp_claim is not None:
                r_cl = (lp_claim * 10 ** 18 + supp // 2) // supp
                gross = (supp * rate + 10 ** 18 // 2) // 10 ** 18
                print(f"   lp_claim={lp_claim} r_clm={r_cl} equal={rate == r_cl}"
                      f"  gross={gross} lp_claim-gross={lp_claim - gross}")
        # treasury's own stored liquidity-pool view, if it exists
        for g in ("getLiquidityPoolBalance()", "getAccruedBalance()"):
            try:
                r = call(L["tre"], sel(g), b)
                print(f"   treasury.{g} -> {r[:2 + 64 * 4]}")
            except RuntimeError as e:
                print(f"   treasury.{g} -> ERR {str(e)[:80]}")


if __name__ == "__main__":
    main()
