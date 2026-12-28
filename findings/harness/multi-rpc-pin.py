#!/usr/bin/env python3
"""Cross-RPC reproducibility pin (S72): the same state read from several providers.

One block, N independent JSON-RPC endpoints, byte-compare of every returned word.
Two payloads:
  A  block identity   : number / hash / parentHash / timestamp per provider
  B  pool state       : four-lane exit-gap inputs (supply, LP, lens rate) + the
                        open-swap liability words from each pool's AmmStorage
If the payloads differ the tick is not reproducible and every number it publishes
is suspect.  Read-only eth_call / eth_getBlockByNumber.  No tx, no fork, no gate op.

  NYX_RPCS=url1,url2 python3 multi-rpc-pin.py [block|latest]
"""
import hashlib
import json
import os
import sys
import urllib.request

from Crypto.Hash import keccak

DEFAULT_RPCS = [
    "https://ethereum-rpc.publicnode.com",
    "https://eth.drpc.org",
    "https://rpc.mevblocker.io",
    "https://cloudflare-eth.com",
]
TIMEOUT = int(os.environ.get("NYX_RPC_TIMEOUT", "45"))

ROUTER = "0x16d104009964e694761C0bf09d7Be49B7E3C26fd"
# pool -> (asset, ipToken, treasury, decimals)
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
STORAGES = {  # AmmStorage per pool (stETH storage is out of scope, read-only readable)
    "stETH": "0x08a8Ec037DF2e54194B397cd7c761631440197c6",
    "weETH": "0x77Fe3a8E8d1d73Df54Ca07674Bf1bD6C5841e3b5",
    "USDC":  "0xB3d1c1aB4D30800162da40eb18B3024154924ba5",
    "USDT":  "0x364f116352EB95033D73822bA81257B8c1f5B1CE",
}


def sel(sig):
    return "0x" + keccak.new(digest_bits=256, data=sig.encode()).hexdigest()[:8]


def word(x):
    return f"{x:064x}"


def words(raw):
    body = raw[2:] if raw.startswith("0x") else raw
    return [body[i:i + 64] for i in range(0, len(body) - len(body) % 64, 64)]


def rpc(url, method, params):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    req = urllib.request.Request(url, body, {"content-type": "application/json",
                                             "user-agent": "nyx-readonly/1.0"})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        res = json.load(r)
    if "result" not in res or res["result"] is None:
        raise RuntimeError(res.get("error") or "no result")
    return res["result"]


def measure(url, blk):
    head = rpc(url, "eth_getBlockByNumber", [blk, False])
    out = {"block": {"number": int(head["number"], 16), "hash": head["hash"],
                     "parentHash": head["parentHash"],
                     "timestamp": int(head["timestamp"], 16)},
           "pools": {}, "openSwap": {}}
    for name, (asset, ipt, treasury, dec) in POOLS.items():
        supply = int(rpc(url, "eth_call", [{"to": ipt, "data": sel("totalSupply()")}, blk]), 16)
        if dec == 18:
            lp = int(rpc(url, "eth_call", [{"to": treasury, "data": sel("getLiquidityPoolBalance()")}, blk]), 16)
            lp_src = "treasury.getLiquidityPoolBalance()"
        else:
            raw = rpc(url, "eth_call",
                      [{"to": ROUTER, "data": sel("getAmmBalance(address)") + word(int(asset, 16))}, blk])
            lp = int(words(raw)[2], 16)
            lp_src = "router.getAmmBalance().word[2]"
        rate = int(rpc(url, "eth_call",
                       [{"to": ROUTER, "data": sel("getIpTokenExchangeRate(address)") + word(int(asset, 16))},
                        blk]), 16)
        num = supply * rate
        gross_hu = (num + 10 ** 18 // 2) // 10 ** 18
        bal = [int(x, 16) for x in words(
            rpc(url, "eth_call", [{"to": STORAGES[name], "data": sel("getBalance()")}, blk]))][:5]
        out["pools"][name] = {"supply": supply, "lp": lp, "rate": rate, "lp_src": lp_src,
                              "gross_hu": gross_hu, "gap_hu": lp - gross_hu,
                              "bound": supply // (2 * 10 ** 18) + 1,
                              "storage_getBalance": bal}
        raw = rpc(url, "eth_call", [{"to": STORAGES[name], "data": "0x6c2c986e"}, blk])  # getBalancesForOpenSwap()
        w = [int(x, 16) for x in words(raw)][:4]
        while len(w) < 4:
            w.append(0)
        out["openSwap"][name] = {"collateralPayFixed": w[0], "notionalPayFixed": w[1],
                                 "collateralReceiveFixed": w[2], "notionalReceiveFixed": w[3]}
    return out


def main():
    blk = sys.argv[1] if len(sys.argv) > 1 else "latest"
    if blk != "latest":
        blk = hex(int(blk))
    urls = [u.strip() for u in os.environ.get("NYX_RPCS", ",".join(DEFAULT_RPCS)).split(",") if u.strip()]
    results, failed = {}, {}
    for u in urls:
        try:
            results[u] = measure(u, blk)
        except Exception as e:  # noqa: BLE001 - a dead provider is data, not a crash
            failed[u] = str(e)
    digests = {u: hashlib.sha256(json.dumps(m, sort_keys=True).encode()).hexdigest()[:16]
               for u, m in results.items()}
    print(f"pin={blk}  providers_ok={len(results)}/{len(urls)}")
    for u in urls:
        print(f"  {u:42s} {'ok  ' + digests[u] if u in results else 'FAIL ' + failed[u][:60]}")
    if not results:
        print("no provider answered")
        return 2
    first = next(iter(results.values()))
    if os.environ.get("NYX_DUMP"):
        with open(os.environ["NYX_DUMP"], "w") as f:
            json.dump(first, f, indent=1, sort_keys=True)
    agree = all(m == first for m in results.values())
    print(f"\ncross-provider byte-equality: {'PASS' if agree else 'FAIL'}")
    b = first["block"]
    print(f"block {b['number']} hash {b['hash']} ts {b['timestamp']}")
    w = 26
    print(f"\n{'pool':6}{'supply':>{w}}{'lp':>{w}}{'rate':>{22}}{'gap(lp-gross)':>{16}}{'bound':>8}  trigger3")
    for name, r in first["pools"].items():
        trig = "VIOLATED" if r["gap_hu"] < -r["bound"] else "ok"
        print(f"{name:6}{r['supply']:>{w}}{r['lp']:>{w}}{r['rate']:>{22}}{r['gap_hu']:>{16}}"
              f"{r['bound']:>8}  {trig}")
    print(f"\n{'pool':6}{'open swaps (cpf/npf/crf/nrf) — all zero => lp carries no swap liability':>78}")
    for name, s in first["openSwap"].items():
        print(f"{name:6} {s['collateralPayFixed']} / {s['notionalPayFixed']} / "
              f"{s['collateralReceiveFixed']} / {s['notionalReceiveFixed']}")
    print(f"\n{'pool':6}{'storage.getBalance() words [0..4]':>46}  lp-in-buckets")
    for name, r in first["pools"].items():
        b = r["storage_getBalance"]
        hits = [i for i, v in enumerate(b) if v == r["lp"]]
        print(f"{name:6} {str(b):>46}  {'index ' + str(hits) if hits else 'not a raw bucket'}")
    return 0 if agree else 3


if __name__ == "__main__":
    sys.exit(main())
