#!/usr/bin/env python3
"""S77: does any stETH swap CLOSE in the 24.4M-24.9M era open a payable exit gap?

S76/M-260 found four closes in two sampled windows, all of them gap-discontinuity
blocks, with a peak positive gap of +1.0013e17 wad (0.0486 % of LP). The residual
question was the FORMULA (when does the rate numerator N follow GLPB at a close) and
the open payability question is simpler and falsifiable:

    gap(b)   = supply(b)*rate(b)/1e18 - GLPB(b)
    ratio(b) = gap(b)/N(b)
    payable  <=> ratio > 0.005   (the 0.5 % redeem fee)

Between resets the gap is monotone drift (M-256), so the era maximum sits at a close
boundary: b-1 (just before a resetting close) or b (just after). This probe enumerates
EVERY router CloseSwap in the era, then measures supply / lens rate / GLPB at b-1 and b
and reports ratio(b)/ratio(b-1) for each. If max ratio <= 0.005 the class is closed for
the era; if any ratio > 0.005 that close is a payable candidate.

Read-only: eth_getLogs / eth_call / eth_blockNumber. No tx, no fork, no gate op.

  RPC_LOGS=https://rpc.mevblocker.io RPC_CALL=https://eth.drpc.org \
    python3 era-close-gap-census.py <fromBlock> <toBlock>
"""
import json
import os
import sys
import time
import urllib.request

RPC_LOGS = os.environ.get("RPC_LOGS", "https://rpc.mevblocker.io")
RPC_CALL = os.environ.get("RPC_CALL", "https://eth.drpc.org")
ROUTER = "0x16d104009964e694761C0bf09d7Be49B7E3C26fd"
STETH = "0xae7ab96520DE3A18E5e111B5EaAb095312D7fE84"
IPSTETH = "0xc40431b6C510AeB45Fbb5e21E40D49F12b0c1F0c"
ST_TRE = "0x63395EDAF74a80aa1155dB7Cd9BBA976a88DeE4E"
FEE_RATE = 5 * 10 ** 15  # 0.5 % redeem fee (wad), S63/S76


# ---- keccak-256 (pure python) ----------------------------------------------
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


def sel(sig):
    return "0x" + keccak256(sig.encode()).hex()[:8]


def aw(a):
    return a[2:].lower().rjust(64, "0")


T_CLOSESWAP = "0x" + keccak256(b"CloseSwap(uint256,address,uint256,address,uint256,uint256)").hex()


def post(rpc, payload, tries=5, timeout=90):
    body = json.dumps(payload).encode()
    last = None
    for a in range(tries):
        try:
            req = urllib.request.Request(rpc, body, {"content-type": "application/json",
                                                     "user-agent": "nyx-readonly/1.0"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.load(r)
        except Exception as e:
            last = e
            time.sleep(1.5 * (a + 1))
    return {"error": {"message": str(last)}}


def batch_logs(from_block, to_block, chunk=10000, per_post=5):
    """CloseSwap logs emitted by the router in [from,to]."""
    out, fails = [], 0
    lo = from_block
    while lo <= to_block:
        reqs = []
        while len(reqs) < per_post and lo <= to_block:
            hi = min(lo + chunk - 1, to_block)
            reqs.append({"jsonrpc": "2.0", "id": lo, "method": "eth_getLogs",
                         "params": [{"fromBlock": hex(lo), "toBlock": hex(hi),
                                     "address": ROUTER, "topics": [T_CLOSESWAP]}]})
            lo = hi + 1
        res = post(RPC_LOGS, reqs)
        if isinstance(res, dict):
            res = [res]
        for r in res:
            if "result" in r and isinstance(r["result"], list):
                out.extend(r["result"])
            else:
                fails += 1
                print(f"  ! getLogs fail: {json.dumps(r.get('error'))[:120]}", file=sys.stderr)
    return out, fails


def call(to, data, blk):
    res = post(RPC_CALL, {"jsonrpc": "2.0", "id": 1, "method": "eth_call",
                          "params": [{"to": to, "data": data}, hex(blk)]})
    if "result" not in res:
        return None
    r = res["result"]
    if not r.startswith("0x") or len(r) < 66:
        return None
    return int(r[2:66], 16)


def snapshot(blk):
    supply = call(IPSTETH, sel("totalSupply()"), blk)
    rate = call(ROUTER, sel("getIpTokenExchangeRate(address)") + aw(STETH), blk)
    glpb = call(ST_TRE, sel("getLiquidityPoolBalance()"), blk)
    if supply is None or rate is None or glpb is None:
        return None
    n = supply * rate // 10 ** 18
    return {"blk": blk, "supply": supply, "rate": rate, "glpb": glpb,
            "N": n, "gap": n - glpb, "ratio_ppm": (n - glpb) * 10 ** 6 // n if n else 0}


def main():
    lo = int(sys.argv[1]) if len(sys.argv) > 1 else 24400000
    hi = int(sys.argv[2]) if len(sys.argv) > 2 else 24900000
    print(f"RPC_LOGS={RPC_LOGS}\nRPC_CALL={RPC_CALL}\nrange {lo}..{hi}\ntopic0 CloseSwap={T_CLOSESWAP}")
    logs, fails = batch_logs(lo, hi)
    print(f"getLogs windows failed: {fails}")
    blocks = {}
    for e in logs:
        b = int(e["blockNumber"], 16)
        swap_id = int(e["topics"][1], 16) if len(e["topics"]) > 1 else None
        d = e["data"][2:]
        words = [int(d[i:i + 64], 16) for i in range(0, len(d) - 63, 64)]
        # CloseSwap(uint256 swapId, address asset, uint256 timestamp, address account, uint256 amount, uint256 fee)
        amt = words[3] if len(words) >= 5 else None
        fee = words[4] if len(words) >= 5 else None
        blocks.setdefault(b, []).append({"swapId": swap_id, "amount": amt, "fee": fee,
                                         "tx": e["transactionHash"]})
    print(f"CloseSwap logs: {len(logs)} in {len(blocks)} distinct blocks")
    for b in sorted(blocks):
        for c in blocks[b]:
            print(f"  block {b} swapId {c['swapId']} amount {c['amount']} fee {c['fee']} tx {c['tx']}")

    rows = []
    for b in sorted(blocks):
        before = snapshot(b - 1)
        after = snapshot(b)
        if not before or not after:
            print(f"  ! snapshot missing at {b}")
            continue
        rows.append((b, before, after))

    print("\nblock      | gap(b-1)          | gap(b)            | ratio(b-1) ppm | ratio(b) ppm | dGLPB")
    worst = None
    for b, bf, af in rows:
        print(f"{b} | {bf['gap']:>+18d} | {af['gap']:>+18d} | {bf['ratio_ppm']:>14d} | "
              f"{af['ratio_ppm']:>12d} | {af['glpb'] - bf['glpb']:>+12d}")
        for snap in (bf, af):
            if worst is None or snap["ratio_ppm"] > worst["ratio_ppm"]:
                worst = snap
    if worst:
        print(f"\nMAX ratio over era = {worst['ratio_ppm']} ppm at block {worst['blk']} "
              f"(gap {worst['gap']} wad, N {worst['N']})")
        print(f"fee threshold = 5000 ppm (0.5 %)  =>  "
              f"{'PAYABLE CANDIDATE' if worst['ratio_ppm'] > 5000 else 'fee-absorbed, not payable'}")
    # era endpoints, since gap is monotone between resets
    for tag, blk in (("era-start", lo), ("era-end", hi)):
        s = snapshot(blk)
        if s:
            print(f"{tag} {blk}: gap {s['gap']:+d} ratio {s['ratio_ppm']} ppm N {s['N']}")


if __name__ == "__main__":
    main()
