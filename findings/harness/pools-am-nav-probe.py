#!/usr/bin/env python3
"""S24 / M-074: is the legacy pool's AM leg valued at NAV, or at `maxWithdraw`?

Read-only: eth_call only (no transaction, no fork).

AmmPoolsService._provideLiquidity / _redeem price the ipToken with
AmmLib.getExchangeRate -> getAccruedBalance, which values the AM position as
    liquidityPool = storage.liquidityPool + IERC4626(am).maxWithdraw(treasury) - storage.vault
`maxWithdraw` is LIQUIDITY-limited (min(share value, idle assets)), so the
mint/redeem rate understates NAV whenever the vault cannot pay out the
treasury's whole position.  This probe measures the gap at one pin:

    nav_vault   = am.convertToAssets(am.balanceOf(treasury))
    meas_vault  = am.maxWithdraw(treasury)
    rate_meas   = (lp + meas_vault - vault) / ipToken.totalSupply()
    rate_nav    = (lp + nav_vault  - vault) / ipToken.totalSupply()

usage: python3 pools-am-nav-probe.py [block]
"""
import json, os, sys, urllib.request

RPC = os.environ.get("RPC", "https://ethereum-rpc.publicnode.com")
POOLS_SERVICE = "0x912AE5D95BD86F4aE6E580a0fA14A124C998f337"
USDC = "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48"
USDT = "0xdAC17F958D2ee523a2206206994597C13D831ec7"
DAI = "0x6B175474E89094C44Da98b954EedeAC495271d0F"
FROM = "0x00000000000000000000000000000000deadbeef"

# ---- keccak-256 (pure python, no deps) -------------------------------------
_RC = [0x0000000000000001, 0x0000000000008082, 0x800000000000808A, 0x8000000080008000,
       0x000000000000808B, 0x0000000080000001, 0x8000000080008081, 0x8000000000008009,
       0x000000000000008A, 0x0000000000000088, 0x0000000080008009, 0x000000008000000A,
       0x000000008000808B, 0x800000000000008B, 0x8000000000008089, 0x8000000000008003,
       0x8000000000008002, 0x8000000000000080, 0x000000000000800A, 0x800000008000000A,
       0x8000000080008081, 0x8000000000008080, 0x0000000080000001, 0x8000000080008008]
_ROT = [[0, 36, 3, 41, 18], [1, 44, 10, 45, 2], [62, 6, 43, 15, 61],
        [28, 55, 25, 21, 56], [27, 20, 39, 8, 14]]
_M = (1 << 64) - 1


def _rotl(x, n):
    return ((x << n) | (x >> (64 - n))) & _M


def _keccak_f(a):
    for rc in _RC:
        c = [a[x][0] ^ a[x][1] ^ a[x][2] ^ a[x][3] ^ a[x][4] for x in range(5)]
        d = [c[(x - 1) % 5] ^ _rotl(c[(x + 1) % 5], 1) for x in range(5)]
        for x in range(5):
            for y in range(5):
                a[x][y] ^= d[x]
        b = [[0] * 5 for _ in range(5)]
        for x in range(5):
            for y in range(5):
                b[y][(2 * x + 3 * y) % 5] = _rotl(a[x][y], _ROT[x][y])
        for x in range(5):
            for y in range(5):
                a[x][y] = b[x][y] ^ ((~b[(x + 1) % 5][y]) & b[(x + 2) % 5][y] & _M)
        a[0][0] ^= rc
    return a


def keccak256(data: bytes) -> bytes:
    rate = 136
    data = bytearray(data) + b"\x01"
    while len(data) % rate:
        data += b"\x00"
    data[-1] ^= 0x80
    a = [[0] * 5 for _ in range(5)]
    for off in range(0, len(data), rate):
        block = data[off:off + rate]
        for i in range(rate // 8):
            lane = int.from_bytes(block[i * 8:(i + 1) * 8], "little")
            a[i % 5][i // 5] ^= lane
        a = _keccak_f(a)
    out = b""
    for i in range(4):
        out += a[i % 5][i // 5].to_bytes(8, "little")
    return out


def sel(sig: str) -> str:
    return "0x" + keccak256(sig.encode()).hex()[:8]


# ---- rpc -------------------------------------------------------------------
def rpc(method, params):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    req = urllib.request.Request(RPC, body, {"content-type": "application/json",
                                             "user-agent": "curl/8.5.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        out = json.loads(r.read())
    if "error" in out:
        raise RuntimeError(f"{method}: {out['error']}")
    return out["result"]


def call(to, data, block):
    return rpc("eth_call", [{"from": FROM, "to": to, "data": data}, hex(block)])


def word(v):
    return hex(v)[2:].rjust(64, "0")


def addr_word(a):
    return a[2:].lower().rjust(64, "0")


def words(ret):
    h = ret[2:]
    return [h[i:i + 64] for i in range(0, len(h), 64)]


def as_int(ret):
    return int(ret, 16) if ret not in ("0x", "") else 0


def main():
    block = int(sys.argv[1]) if len(sys.argv) > 1 else int(rpc("eth_blockNumber", []), 16)
    print(f"# block={block} rpc={RPC}")
    for sig in ["balanceOf(address)", "totalSupply()", "convertToAssets(uint256)",
                "maxWithdraw(address)", "totalAssets()", "maxDeposit(address)", "asset()"]:
        print(f"#   sel {sig} = {sel(sig)}")

    cfg_sel = sel("getAmmPoolServiceConfiguration(address)")
    for name, asset in (("USDC", USDC), ("USDT", USDT), ("DAI", DAI)):
        print(f"\n== {name} {asset}")
        try:
            raw = call(POOLS_SERVICE, cfg_sel + addr_word(asset), block)
        except RuntimeError as e:
            print(f"   getAmmPoolServiceConfiguration -> {e}")
            continue
        w = words(raw)
        cfg = {
            "asset": "0x" + w[0][24:],
            "decimals": int(w[1], 16),
            "ipToken": "0x" + w[2][24:],
            "ammStorage": "0x" + w[3][24:],
            "ammTreasury": "0x" + w[4][24:],
            "assetManagement": "0x" + w[5][24:],
            "redeemFeeRate": int(w[6], 16),
            "redeemLpMaxCollateralRatio": int(w[7], 16),
        }
        if cfg["assetManagement"] == "0x" + "0" * 40:
            print(f"   {json.dumps(cfg)}  (no AM wired)")
            continue
        for k, v in cfg.items():
            print(f"   cfg.{k} = {v}")

        st = words(call(cfg["ammStorage"], sel("getBalance()"), block))
        # IporTypes.AmmBalancesMemory: (totalCollateralPayFixed, totalCollateralReceiveFixed, liquidityPool, vault)
        cpf, crf, lp, vault = (int(x, 16) for x in st[:4])
        supply = as_int(call(cfg["ipToken"], sel("totalSupply()"), block))
        am, tre = cfg["assetManagement"], cfg["ammTreasury"]
        shares = as_int(call(am, sel("balanceOf(address)") + addr_word(tre), block))
        nav = as_int(call(am, sel("convertToAssets(uint256)") + word(shares), block))
        meas = as_int(call(am, sel("maxWithdraw(address)") + addr_word(tre), block))
        ta = as_int(call(am, sel("totalAssets()"), block))
        ts = as_int(call(am, sel("totalSupply()"), block))
        idle = as_int(call(cfg["asset"], sel("balanceOf(address)") + addr_word(am), block))
        try:
            md = as_int(call(am, sel("maxDeposit(address)") + addr_word(tre), block))
        except RuntimeError:
            md = -1
        dec = cfg["decimals"]
        scale = 10 ** dec

        print(f"   storage.liquidityPool = {lp} ({lp/1e18:.18f} wad)")
        print(f"   storage.collatPF={cpf} collatRF={crf} storage.vault = {vault} ({vault/1e18:.18f} wad)")
        print(f"   ipToken.totalSupply    = {supply} ({supply/1e18:.18f} wad)")
        print(f"   am.balanceOf(treasury) = {shares} shares")
        print(f"   am.convertToAssets     = {nav} ({nav/scale:.6f} {name})   <- NAV")
        print(f"   am.maxWithdraw(treasury)= {meas} ({meas/scale:.6f} {name})   <- what the pool uses")
        print(f"   am.totalAssets={ta} am.totalSupply={ts} am idle {name}={idle} ({idle/scale:.6f})")
        print(f"   am.maxDeposit(treasury) = {md}")
        gap = nav - meas
        print(f"   NAV - maxWithdraw = {gap} wei ({gap/scale:.6f} {name})")
        if supply:
            # AmmLib.getAccruedBalance converts the ERC4626 amount to WAD before combining
            meas_wad = meas * 10 ** (18 - dec)
            nav_wad = nav * 10 ** (18 - dec)
            lp_meas = lp + meas_wad - vault
            lp_nav = lp + nav_wad - vault
            r_meas = lp_meas * 10 ** 18 // supply
            r_nav = lp_nav * 10 ** 18 // supply
            print(f"   rate_meas = {r_meas} ({r_meas/1e18:.18f})")
            print(f"   rate_nav  = {r_nav} ({r_nav/1e18:.18f})")
            if r_meas:
                print(f"   rate_nav/rate_meas - 1 = {(r_nav/r_meas - 1) * 100:.6f} %")
            print(f"   maxWithdraw is liquidity-capped: {'NO (== NAV)' if gap == 0 else 'YES'}")
            # ipTokens a 1.0-asset deposit mints at each rate
            one = 10 ** 18  # wadAssetAmount for 1.0 asset unit
            print(f"   1.0 {name} deposit mints: meas={one * 10**18 // r_meas} nav={one * 10**18 // r_nav}"
                  f"  (delta={one*10**18//r_meas - one*10**18//r_nav} ipToken wei)")
        try:
            print(f"   lens getIpTokenExchangeRate = "
                  f"{as_int(call('0x16d104009964e694761C0bf09d7Be49B7E3C26fd', sel('getIpTokenExchangeRate(address)') + addr_word(asset), block))}")
        except RuntimeError as e:
            print(f"   lens getIpTokenExchangeRate -> {e}")


if __name__ == "__main__":
    main()
