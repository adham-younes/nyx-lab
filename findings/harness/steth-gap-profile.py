#!/usr/bin/env python3
"""S75b: gap-vs-block profile for the stETH rate identity across the 24.4M-24.9M window.

M-250 left the "third term" UNKNOWN. M-255/S75 showed that at 24,725,990..24,726,300
`supply` is constant while the lens rate RISES (~1.17e-12/block) and GLPB FALLS
(~1.15e-12/block), i.e. the rate numerator is an accruing quantity, not GLPB.
Open question: is that deviation a smooth sawtooth (accumulate, then reset on the
daily Lido rebase), and what is its period?

  gap(blk) = supply*rate//1e18 - GLPB

Read-only eth_call at historical blocks. No transaction, no fork, no gate op.

  RPC=https://eth.drpc.org python3 steth-gap-profile.py <start_block> <step> <count>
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
ST_TRE = "0x63395EDAF74a80aa1155dB7Cd9BBA976a88DeE4E"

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
        for i in range(rate // 8):
            lane = int.from_bytes(data[off + i * 8:off + (i + 1) * 8], "little")
            a[i % 5][i // 5] ^= lane
        a = _keccak_f(a)
    out = b""
    for i in range(4):
        out += a[i % 5][i // 5].to_bytes(8, "little")
    return out


def sel(sig):
    return "0x" + keccak256(sig.encode()).hex()[:8]


def aw(a):
    return a[2:].lower().rjust(64, "0")


def call(to, data, blk):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "eth_call",
                       "params": [{"to": to, "data": data}, blk]}).encode()
    req = urllib.request.Request(RPC, body, {"content-type": "application/json",
                                             "user-agent": "nyx-readonly/1.0"})
    last = None
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                res = json.load(r)
            if "result" not in res:
                return None
            return int(res["result"][2:66], 16)
        except Exception as e:
            last = e
            time.sleep(1.5 * (attempt + 1))
    return None


def gap(blk):
    s = call(IPSTETH, sel("totalSupply()"), blk)
    r = call(ROUTER, sel("getIpTokenExchangeRate(address)") + aw(STETH), blk)
    g = call(ST_TRE, sel("getLiquidityPoolBalance()"), blk)
    if None in (s, r, g):
        return None
    n = s * r // 10 ** 18
    return s, r, g, n - g


if __name__ == "__main__":
    start, step, count = (int(x) for x in sys.argv[1:4])
    print(f"RPC={RPC}  start={start} step={step} count={count}")
    print(f"{'block':>10} {'supply':>24} {'GLPB':>24} {'N-GLPB':>20} {'d(gap)':>18}")
    prev = None
    for i in range(count):
        b = start + i * step
        res = gap(hex(b))
        if res is None:
            print(f"{b:>10} READ_FAIL")
            continue
        s, r, g, gp = res
        d = "" if prev is None else f"{gp - prev:>18}"
        print(f"{b:>10} {s:>24} {g:>24} {gp:>20} {d}")
        prev = gp
