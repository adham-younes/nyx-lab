#!/usr/bin/env python3
"""S75: identify the third term in the stETH mint/redeem rate at 24.4M-24.8M.

At 24,726,190 the lens rate is `supply*rate/1e18 = 203,749.724497785947381`, which is
54.131312252159336 stETH ABOVE `treasury.getLiquidityPoolBalance()` (M-250). The AM NAV
channel is 0 (NAV == maxWithdraw) and idle stETH does not close the gap. This probe reads
every plausible numerator candidate at a historical pin and tests each one exactly:

  candidates
    A  GLPB                                  (treasury.getLiquidityPoolBalance)
    B  storage.getBalance()[2]               (stored liquidityPool bucket)
    C  B + maxWithdraw(treasury) - storage.vault   (legacy-claim form)
    D  B + maxWithdraw(treasury)            (bucket as treasury LP, no vault leg)
    E  float + maxWithdraw - publicationFee - treasuryBucket
    F  storage.getAccruedBalance()[?]        (AmmLib accrued view, if the selector exists)
    G  B - collatPayFixed - collatReceiveFixed
    H  treasury.getBalance()[?]              (AmmTreasuryBaseV2 struct view)

Read-only eth_call at a historical block (archive endpoint required).
No transaction, no fork, no gate op.

  RPC=https://eth.drpc.org python3 steth-rate-third-term.py <block> [<block> ...]
"""
import json
import os
import sys
import time
import urllib.request

RPC = os.environ.get("RPC", "https://eth.drpc.org")
ROUTER = "0x16d104009964e694761C0bf09d7Be49B7E3C26fd"
STETH = "0xae7ab96520DE3A18E5e111B5EaAb095312D7fE84"
IPSTETH = "0xc40431b6C510AeB45Fbb5e21E40D49F12b0c1F0c"
ST_TRE = "0x63395EDAF74a80aa1155dB7Cd9BBA976a88DeE4E"   # AmmTreasuryEthProxy
ST_STORE = "0x08a8Ec037DF2e54194B397cd7c761631440197c6"  # AmmStorage stETH
ST_AM = "0xB8a451107A9f87FDe481D4D686247D6e43Ed715e"     # Fusion stETH looping

# ---- keccak-256 (pure python, no deps) -------------------------------------
_RC = [0x0000000000000001, 0x0000000000008082, 0x800000000000808A, 0x8000000080008000,
       0x000000000000808B, 0x0000000080000001, 0x8000000080008081, 0x8000000000008009,
       0x000000000000008A, 0x0000000000000088, 0x0000000080008009, 0x000000008000000A,
       0x000000008000808B, 0x800000000000008B, 0x8000000000008089, 0x8000000000008003,
       0x8000000000008002, 0x8000000000000080, 0x000000000000800A, 0x800000008000000A,
       0x8000000080008081, 0x8000000000008080, 0x0000000080000001, 0x8000000080008008]
_M = (1 << 64) - 1
_R = [[0, 36, 3, 41, 18], [1, 44, 10, 45, 2], [62, 6, 43, 15, 61],
      [28, 55, 25, 21, 56], [27, 20, 39, 8, 14]]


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
                b[y][(2 * x + 3 * y) % 5] = _rotl(a[x][y], _R[x][y])
        for x in range(5):
            for y in range(5):
                a[x][y] = b[x][y] ^ ((~b[(x + 1) % 5][y]) & b[(x + 2) % 5][y])
        a[0][0] ^= rc
    return a


def keccak256(data: bytes) -> bytes:
    rate = 136
    data = bytearray(data) + b"\x01"
    while len(data) % rate:
        data += b"\x00"
    data[-1] |= 0x80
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


def word(x):
    return f"{x:064x}"


def aw(a):
    return a[2:].lower().rjust(64, "0")


def call(to, data, blk):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "eth_call",
                       "params": [{"to": to, "data": data}, blk]}).encode()
    req = urllib.request.Request(RPC, body, {"content-type": "application/json",
                                             "user-agent": "nyx-readonly/1.0"})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                res = json.load(r)
            if "result" not in res:
                return "ERR:" + json.dumps(res.get("error"))[:100]
            return res["result"]
        except Exception as e:
            last = e
            time.sleep(1.5 * (attempt + 1))
    return "EXC:" + str(last)[:100]


def num(res):
    """int if the call returned >=32 bytes, else (tag, text)."""
    if res.startswith("0x") and len(res) >= 66:
        return int(res[2:66], 16)
    return None


def words(res):
    if not res.startswith("0x") or len(res) < 66:
        return []
    body = res[2:]
    return [int(body[i:i + 64], 16) for i in range(0, len(body), 64)]


def half_up(x, y):
    return (x + y // 2) // y


def probe(blk):
    print(f"\n=== block {blk} ===")
    supply = num(call(IPSTETH, sel("totalSupply()"), blk))
    rate = num(call(ROUTER, sel("getIpTokenExchangeRate(address)") + aw(STETH), blk))
    glpb = num(call(ST_TRE, sel("getLiquidityPoolBalance()"), blk))
    lens = words(call(ROUTER, sel("getAmmBalance(address)") + aw(STETH), blk))
    sb = words(call(ST_STORE, sel("getBalance()"), blk))
    accB = call(ST_STORE, sel("getAccruedBalance()"), blk)
    accT = call(ST_TRE, sel("getAccruedBalance()"), blk)
    tb = words(call(ST_TRE, sel("getBalance()"), blk))
    openswap = words(call(ST_STORE, sel("getBalancesForOpenSwap()"), blk))
    floatb = num(call(STETH, sel("balanceOf(address)") + aw(ST_TRE), blk))
    maxwd = num(call(ST_AM, sel("maxWithdraw(address)") + aw(ST_TRE), blk))
    print(f"supply          = {supply}")
    print(f"rate            = {rate}")
    print(f"numerator       = {supply*rate//10**18 if supply else 0}")
    print(f"GLPB            = {glpb}")
    print(f"lens getAmmBalance words = {lens}")
    print(f"storage.getBalance words = {sb}   {len(sb)} words")
    print(f"treasury.getBalance words= {tb}   {len(tb)} words")
    print(f"getBalancesForOpenSwap   = {openswap}")
    print(f"getAccruedBalance(storage)= {str(accB)[:260]}")
    print(f"getAccruedBalance(treasury)= {str(accT)[:260]}")
    print(f"float(stETH@treasury)    = {floatb}")
    print(f"AM.maxWithdraw           = {maxwd}")
    if not (supply and rate and glpb):
        return
    N = supply * rate // 10 ** 18
    cands = {"A GLPB": glpb}
    if len(sb) >= 4:
        collatPF, collatRF, lp_b, vault = sb[0], sb[1], sb[2], sb[3]
        cands["B lp_bucket"] = lp_b
        if maxwd is not None:
            cands["C lp_bucket+maxWd-vault"] = lp_b + maxwd - vault
            cands["D lp_bucket+maxWd"] = lp_b + maxwd
        cands["G lp_bucket-collatPF-collatRF"] = lp_b - collatPF - collatRF
        print(f"  (collatPF={collatPF} collatRF={collatRF} lp_bucket={lp_b} vault={vault})")
    if len(tb) >= 4 and floatb is not None:
        cands["E float+maxWd-pubFee-treas"] = floatb + (maxwd or 0) - tb[2] - tb[3]
        print(f"  (treasury bt: pubFee={tb[2]} treasury={tb[3]})")
    for name, v in cands.items():
        print(f"  candidate {name:32s} = {v:>40d}  delta={v-N:+d}  {'MATCH' if v == N else ''}")
    if accT.startswith("0x") and len(accT) > 66:
        aw_ = words(accT)
        for i, v in enumerate(aw_[:8]):
            print(f"  accT[{i}] = {v}")


if __name__ == "__main__":
    blocks = [int(x) for x in sys.argv[1:]] or [24726190]
    print(f"RPC={RPC}")
    for b in blocks:
        probe(hex(b))
