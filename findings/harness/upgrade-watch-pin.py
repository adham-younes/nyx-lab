#!/usr/bin/env python3
"""Read-only tick probe (no cast/anvil required).

  python3 upgrade-watch-pin.py [block|latest]

Parts
  A  upgrade watch : EIP-1967 impl slot of the 8 in-scope proxies + keccak of the
                     runtime code of the 4 immutable ipTokens + router paused()/lock
  B  drift pin     : four-pool solvency (supply / float / AM maxWithdraw / rate)
  C  stETH exit    : vault idle, withdraw() bisect from the treasury (M-084 method),
                     end-to-end router redeem bisect via balance state-override (M-085)

eth_call / eth_getStorageAt / eth_getCode only.  No transaction, no fork, no gate op.
"""
import json
import os
import sys
import time
import urllib.request
from decimal import Decimal as D

from Crypto.Hash import keccak

RPC = os.environ.get("NYX_RPC", "https://ethereum-rpc.publicnode.com")

# ---- in-scope set (12 contracts) -------------------------------------------------
PROXIES = {
    "router":     "0x16d104009964e694761C0bf09d7Be49B7E3C26fd",
    "treasEth":   "0x63395EDAF74a80aa1155dB7Cd9BBA976a88DeE4E",
    "treasWeEth": "0xcC2fF2D38666723ea56c122097F6215B90d74196",
    "treasUsdc":  "0x137000352B4ed784e8fa8815d225c713AB2e7Dc9",
    "treasUsdt":  "0x28BC58e600eF718B9E97d294098abecb8c96b687",
    "storUsdc":   "0xB3d1c1aB4D30800162da40eb18B3024154924ba5",
    "storUsdt":   "0x364f116352EB95033D73822bA81257B8c1f5B1CE",
    "storWeEth":  "0x77Fe3a8E8d1d73Df54Ca07674Bf1bD6C5841e3b5",
}
IPTOKENS = {
    "ipUSDC":  "0x7c0e72f431FD69560D951e4C04A4de3657621a88",
    "ipUSDT":  "0x9Bd2177027edEE300DC9F1fb88F24DB6e5e1edC6",
    "ipweETH": "0xaC5B04988BC71bEE96f8D93040777Db3ef166125",
    "ipstETH": "0xc40431b6C510AeB45Fbb5e21E40D49F12b0c1F0c",
}
EIP1967_IMPL = 0x360894A13BA1A3210667C828492DB98DCA3E2076CC3735A920A3CA505D382BBC

STETH = "0xae7ab96520DE3A18E5e111B5EaAb095312D7fE84"
WEETH = "0xCd5fE23C85820F7B72D0926FC9b05b43E359b7ee"
USDC = "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48"
USDT = "0xdAC17F958D2ee523a2206206994597C13D831ec7"
T = {  # treasury holding the pool float
    "stETH": "0x63395EDAF74a80aa1155dB7Cd9BBA976a88DeE4E",
    "weETH": "0xcC2fF2D38666723ea56c122097F6215B90d74196",
    "USDC":  "0x137000352B4ed784e8fa8815d225c713AB2e7Dc9",
    "USDT":  "0x28BC58e600eF718B9E97d294098abecb8c96b687",
}
AM = {  # asset-management leg (vault) per pool
    "stETH": "0xB8a451107A9f87FDe481D4D686247D6e43Ed715e",
    "weETH": "0x087b40429637F5366175b1c9379613b01d00a860",
    "USDC":  "0x43Ee0243eA8CF02f7087d8B16C8D2007CC9c7cA2",
    "USDT":  "0xAbAb980f0eCB232D52f422C6B68D25C3d0c18E3e",
}
ASSET = {"stETH": STETH, "weETH": WEETH, "USDC": USDC, "USDT": USDT}
DEC = {"stETH": 18, "weETH": 18, "USDC": 6, "USDT": 6}
IPTOK = {"stETH": "ipstETH", "weETH": "ipweETH", "USDC": "ipUSDC", "USDT": "ipUSDT"}

# S29/M-091 pin (block 26,708,272/273) for the SAME comparison
S29_IMPL = {
    "router":     "0xcc735caf5354415308dbd826e9734a70b69461d6",
    "treasEth":   "0x30ae182cc30d312dd4f2824c635b8dc5f805153c",
    "treasWeEth": "0xb1c0ccb170f0af6ec8ad6a8622d0136fb744f0c0",
    "treasUsdc":  "0x866d6c951c4b29120e5a545440280ad8d4a0eb49",
    "treasUsdt":  "0xabcb3ad4f5ec4f662c4e253916d952244049a82b",
    "storUsdc":   "0x91c35e8edc103468692d2394b48b0b3d228f6ab1",
    "storUsdt":   "0x622827f76a106aa9f4399d8e2f5ff9822a593f2e",
    "storWeEth":  "0x4f4f1613e9bb13e874d1d066dfeb2aacfe84ef8c",
}


def sel(sig):
    if ")(" in sig:                      # cast-ism "f()(uint256)" -> "f()"
        sig = sig.split(")(")[0] + ")"
    k = keccak.new(digest_bits=256)
    k.update(sig.encode())
    return "0x" + k.hexdigest()[:8]


def w(x, n=64):
    return hex(x)[2:].rjust(n, "0")


def addr(a):
    return a.lower()[2:].rjust(64, "0")


_id = [0]


def rpc(method, params):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    for attempt in range(4):
        try:
            req = urllib.request.Request(RPC, data=body, headers={"content-type": "application/json", "user-agent": "nyx-readonly/1.0"})
            with urllib.request.urlopen(req, timeout=30) as r:
                j = json.loads(r.read())
            if "error" in j:
                raise RuntimeError(j["error"].get("message"))
            return j["result"]
        except Exception as e:  # noqa: BLE001 - retry transport errors only
            if "revert" in str(e).lower() or attempt == 3:
                raise
            print(f"# rpc retry {attempt+1} {method}: {e}", file=sys.stderr)
            time.sleep(2)


def call(to, data, frm=None, override=None, blk="latest"):
    tx = {"to": to, "data": data}
    if frm:
        tx["from"] = frm
    params = [tx, blk]
    if override:
        params.append(override)
    return rpc("eth_call", params)


def u(to, sig, args="", blk="latest", frm=None):
    out = call(to, sel(sig) + args, frm=frm, blk=blk)
    return int(out, 16) if out and out != "0x" else 0


def main():
    blk = sys.argv[1] if len(sys.argv) > 1 else "latest"
    if blk != "latest":
        blk = hex(int(blk))
    bn = int(rpc("eth_blockNumber", []), 16) if blk == "latest" else int(blk, 16)
    print(f"block={bn}")

    # ---- A upgrade watch ---------------------------------------------------------
    print("\n[A] implementation slots (EIP-1967)")
    for name, p in PROXIES.items():
        s = rpc("eth_getStorageAt", [p, hex(EIP1967_IMPL), blk])
        impl = "0x" + s[-40:]
        verdict = "SAME" if impl == S29_IMPL[name] else "CHANGED"
        print(f"{name:11s} {impl}  {verdict}")
    print("\n[A] immutable ipToken runtime code (keccak256 of eth_getCode)")
    for name, p in IPTOKENS.items():
        code = rpc("eth_getCode", [p, blk])
        k = keccak.new(digest_bits=256)
        k.update(bytes.fromhex(code[2:]))
        print(f"{name:8s} bytes={(len(code)-2)//2:5d} keccak=0x{k.hexdigest()}")
    try:
        paused = u(PROXIES["router"], "paused()(bool)", blk=blk)
        print(f"\nrouter.paused()          = {paused}")
    except RuntimeError as e:
        print(f"\nrouter.paused()          = REVERT ({e}) [selector not routed]")
    print(f"router reentrancy slot   = 0x{rpc('eth_getStorageAt', [PROXIES['router'], hex(1000004), blk])[-64:]}")

    # ---- B drift pin -------------------------------------------------------------
    print("\n[B] four-pool drift pin")
    rate = {}
    for pool in ("stETH", "weETH", "USDC", "USDT"):
        a = ASSET[pool]
        supply = u(IPTOKENS[IPTOK[pool]], "totalSupply()(uint256)", blk=blk)
        flo = u(a, "balanceOf(address)(uint256)", addr(T[pool]), blk=blk)
        am = u(AM[pool], "maxWithdraw(address)(uint256)", addr(T[pool]), blk=blk)
        r = u(PROXIES["router"], "getIpTokenExchangeRate(address)(uint256)", addr(a), blk=blk)
        rate[pool] = r
        lp_wad = D(r) * D(supply) / D(10**18)          # accrued LP in wad
        if pool in ("USDC", "USDT"):
            lp = lp_wad / D(10**12)                    # legacy: 6-dec asset
            assets = D(flo) + D(am)
            print(f"{pool:5s} supply={D(supply)/D(10**18):.6f} float={D(flo)/D(10**6):.6f} "
                  f"AM={D(am)/D(10**6):.6f} LP={lp/D(10**6):.6f} "
                  f"surplus={(assets-lp)/D(10**6):.6f} coverage={assets/lp:.6f}x")
        else:
            lp = lp_wad
            assets = D(flo) + D(am)
            print(f"{pool:5s} supply={D(supply)/D(10**18):.18f} float={D(flo)/D(10**18):.18f} "
                  f"AM={D(am)/D(10**18):.18f} LP={lp/D(10**18):.18f} "
                  f"coverage={assets/lp:.6f}x rate={D(r)/D(10**18):.18f}")

    # ---- C stETH exit bound ------------------------------------------------------
    v = AM["stETH"]
    total_assets = u(v, "totalAssets()(uint256)", blk=blk)
    total_supply = u(v, "totalSupply()(uint256)", blk=blk)
    shares = u(v, "balanceOf(address)(uint256)", addr(T["stETH"]), blk=blk)
    nav = u(v, "convertToAssets(uint256)(uint256)", w(shares), blk=blk)
    maxw = u(v, "maxWithdraw(address)(uint256)", addr(T["stETH"]), blk=blk)
    idle = u(STETH, "balanceOf(address)(uint256)", addr(v), blk=blk)
    print("\n[C] stETH AM vault 0xb8a45110")
    print(f"totalAssets={D(total_assets)/D(10**18):.18f} totalSupply={D(total_supply)/D(10**18):.8f}")
    print(f"treasury shares={D(shares)/D(10**18):.8f} NAV(convertToAssets)={D(nav)/D(10**18):.18f}")
    print(f"maxWithdraw(T)={D(maxw)/D(10**18):.18f}  idle(stETH held by vault)={D(idle)/D(10**18):.18f}")
    print(f"over-report(maxWithdraw/idle) = {D(maxw)/D(idle):.2f}x" if idle else "idle=0 -> full wall")

    def withdraw_ok(assets):
        data = sel("withdraw(uint256,address,address)") + w(assets) + addr(T["stETH"]) + addr(T["stETH"])
        try:
            call(v, data, frm=T["stETH"], blk=blk)
            return True
        except RuntimeError:
            return False

    lo, hi = 0, maxw + 1  # invariant: withdraw_ok(lo) true, withdraw_ok(hi) false
    if withdraw_ok(maxw):
        lo = maxw
        print("withdraw(maxWithdraw) OK -> no wall at this pin")
    else:
        for _ in range(40):
            mid = (lo + hi) // 2
            if withdraw_ok(mid):
                lo = mid
            else:
                hi = mid
            if hi - lo <= 1:
                break
    print(f"withdraw() max OK={lo} ({D(lo)/D(10**18):.18f})  first revert={hi} "
          f"({D(hi)/D(10**18):.18f})  bound-idle={D(lo)-D(idle):.18f}")

    # end-to-end redeem bound, ipstETH balance forced via state override (slot 2, M-085)
    holder = "0x00000000000000000000000000000000000Fa110"
    k = keccak.new(digest_bits=256)
    k.update(bytes.fromhex(addr(holder)) + bytes.fromhex(w(2)))   # mapping slot 2 (M-085)
    slot = "0x" + k.hexdigest()
    r_ip = rate["stETH"]

    def redeem_ok(ip):
        ov = {IPTOKENS["ipstETH"]: {"stateDiff": {slot: "0x%064x" % ip}}}
        data = sel("redeemFromAmmPoolStEth(address,uint256)") + addr(holder) + w(ip)
        try:
            call(PROXIES["router"], data, frm=holder, override=ov, blk=blk)
            return True
        except RuntimeError:
            return False

    lo2, hi2 = 0, 10**19  # 0 .. 10 ipstETH
    if redeem_ok(hi2):
        print("redeem 10 ipstETH OK -> no wall at this pin")
    else:
        for _ in range(40):
            mid = (lo2 + hi2) // 2
            if redeem_ok(mid):
                lo2 = mid
            else:
                hi2 = mid
            if hi2 - lo2 <= 10**12:
                break
        gross = D(lo2) * D(r_ip) / D(10**18)
        lp_steth = D(rate["stETH"]) * D(u(IPTOKENS["ipstETH"], "totalSupply()(uint256)", blk=blk)) / D(10**18)
        print(f"end-to-end redeem max ipstETH={lo2} ({D(lo2)/D(10**18):.18f}) "
              f"gross stETH={gross/D(10**18):.6f} = {100*gross/lp_steth:.3f}% of LP({lp_steth/D(10**18):.6f})")


if __name__ == "__main__":
    main()
