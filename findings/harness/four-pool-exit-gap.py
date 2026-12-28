#!/usr/bin/env python3
"""Full-supply exit gap per IPOR pool at ONE block (S70 trigger 3).

gross = division(supply*rate, 1e18) with the deployed half-up IporMath.division;
gap = lp - gross  (negative => the pool cannot pay a full-supply exit);
bound = supply/2e18 + 1 wei is the largest over-shoot half-up can produce.

Read-only eth_call.  No transaction, no fork, no gate op.

  python3 four-pool-exit-gap.py [block|latest]
"""
import json
import sys
import urllib.request

from Crypto.Hash import keccak

RPC = "https://ethereum-rpc.publicnode.com"
ROUTER = "0x16d104009964e694761C0bf09d7Be49B7E3C26fd"
POOLS = {
    "stETH": ("0xae7ab96520DE3A18E5e111B5EaAb095312D7fE84", "0xc40431b6C510AeB45Fbb5e21E40D49F12b0c1F0c",
              "0x63395EDAF74a80aa1155dB7Cd9BBA976a88DeE4E", 18),
    "weETH": ("0xCd5fE23C85820F7B72D0926FC9b05b43E359b7ee", "0xaC5B04988BC71bEE96f8D93040777Db3ef166125",
              "0xcC2fF2D38666723ea56c122097F6215B90d74196", 18),
    "USDC":  ("0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48", "0x7c0e72f431FD69560D951e4C04A4de3657621a88",
              "0x137000352B4ed784e8fa8815d225c713AB2e7Dc9", 6),
    "USDT":  ("0xdAC17F958D2ee523a2206206994597C13D831ec7", "0x9Bd2177027edEE300DC9F1fb88F24DB6e5e1edC6",
              "0x28BC58e600eF718B9E97d294098abecb8c96b687", 6),
}


def sel(sig):
    return "0x" + keccak.new(digest_bits=256, data=sig.encode()).hexdigest()[:8]


def word(x):
    return f"{x:064x}"


def call(to, data, blk):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "eth_call",
                       "params": [{"to": to, "data": data}, blk]}).encode()
    req = urllib.request.Request(RPC, body, {"content-type": "application/json"})
    with urllib.request.urlopen(req, timeout=45) as r:
        res = json.load(r)
    if "result" not in res:
        raise RuntimeError(res.get("error"))
    return res["result"]


def main():
    blk = sys.argv[1] if len(sys.argv) > 1 else "latest"
    if blk != "latest":
        blk = hex(int(blk))
    print(f"block={blk}  (single-block read: every value below is at this block)")
    rows = []
    for name, (asset, ipt, treasury, dec) in POOLS.items():
        supply = int(call(ipt, sel("totalSupply()"), blk), 16)
        if dec == 18:                      # BaseV1 lanes: the treasury's own claim
            lp = int(call(treasury, sel("getLiquidityPoolBalance()"), blk), 16)
            lp_src = "treasury.getLiquidityPoolBalance()"
        else:                              # legacy lanes: router lens word[2]
            raw = call(ROUTER, sel("getAmmBalance(address)") + word(int(asset, 16)), blk)
            lp = int(raw[2 + 64 * 2:2 + 64 * 3], 16)
            lp_src = "router.getAmmBalance().liquidityPool"
        rate = int(call(ROUTER, sel("getIpTokenExchangeRate(address)") + word(int(asset, 16)), blk), 16)
        num = supply * rate
        gross_hu = (num + 10 ** 18 // 2) // 10 ** 18
        gross_floor = num // 10 ** 18
        bound = supply // (2 * 10 ** 18) + 1
        rows.append(dict(pool=name, supply=supply, lp=lp, rate=rate, lp_src=lp_src,
                         gross_hu=gross_hu, gross_floor=gross_floor,
                         gap_hu=lp - gross_hu, gap_floor=lp - gross_floor, bound=bound))
    w = 26
    print(f"{'pool':6}{'supply':>{w}}{'lp':>{w}}{'gross(half-up)':>{w}}{'gap=lp-gross':>{14}}"
          f"{'bound':>8}  trigger3")
    for r in rows:
        trig = "VIOLATED" if r["gap_hu"] < -r["bound"] else "ok"
        print(f"{r['pool']:6}{r['supply']:>{w}}{r['lp']:>{w}}{r['gross_hu']:>{w}}"
              f"{r['gap_hu']:>{14}}{r['bound']:>8}  {trig}")
    print("\ncheck: rate == half_up(lp*1e18/supply) ?")
    for r in rows:
        hu = (r["lp"] * 10 ** 18 + r["supply"] // 2) // r["supply"]
        print(f"  {r['pool']:6} lens={r['rate']:>24} half_up(lp)={hu:>24} {'MATCH' if hu == r['rate'] else 'MISMATCH'}")
    print("\njson:", json.dumps(rows))


if __name__ == "__main__":
    main()
