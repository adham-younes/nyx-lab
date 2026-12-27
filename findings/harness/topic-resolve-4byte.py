#!/usr/bin/env python3
"""Resolve unknown topic0 hashes against the public 4byte.directory registry and
VERIFY the answer locally (keccak(name) must reproduce the topic0). Read-only.

Usage:
  python3 topic-resolve-4byte.py <topics.json> <topic0> [<topic0> ...]
Overwrites topics.json with the resolved signatures merged in ("src":"4byte:verified").
"""
import json, sys, time, urllib.request
sys.path.insert(0, __file__.rsplit("/", 1)[0])
from importlib import import_module

census = import_module("scope-full-life-event-census") if False else None  # keep lint quiet


def keccak256(data: bytes) -> bytes:
    MASK = (1 << 64) - 1
    RC = [0x0000000000000001, 0x0000000000008082, 0x800000000000808A, 0x8000000080008000,
          0x000000000000808B, 0x0000000080000001, 0x8000000080008081, 0x8000000000008009,
          0x000000000000008A, 0x0000000000000088, 0x0000000080008009, 0x000000008000000A,
          0x000000008000808B, 0x800000000000008B, 0x8000000000008089, 0x8000000000008003,
          0x8000000000008002, 0x8000000000000080, 0x000000000000800A, 0x800000008000000A,
          0x8000000080008081, 0x8000000000008080, 0x0000000080000001, 0x8000000080008008]
    ROT = [[0, 36, 3, 41, 18], [1, 44, 10, 45, 2], [62, 6, 43, 15, 61],
           [28, 55, 25, 21, 56], [27, 20, 39, 8, 14]]

    def rol(x, n):
        return ((x << n) | (x >> (64 - n))) & MASK if n else x

    def f(a):
        for rnd in range(24):
            c = [a[x][0] ^ a[x][1] ^ a[x][2] ^ a[x][3] ^ a[x][4] for x in range(5)]
            d = [c[(x - 1) % 5] ^ rol(c[(x + 1) % 5], 1) for x in range(5)]
            for x in range(5):
                for y in range(5):
                    a[x][y] ^= d[x]
            b = [[0] * 5 for _ in range(5)]
            for x in range(5):
                for y in range(5):
                    b[y][(2 * x + 3 * y) % 5] = rol(a[x][y], ROT[x][y])
            for x in range(5):
                for y in range(5):
                    a[x][y] = b[x][y] ^ ((~b[(x + 1) % 5][y]) & b[(x + 2) % 5][y])
            a[0][0] ^= RC[rnd]

    rate, msg = 136, bytearray(data) + b"\x01"
    while len(msg) % rate:
        msg.append(0)
    msg[-1] |= 0x80
    st = [[0] * 5 for _ in range(5)]
    for off in range(0, len(msg), rate):
        blk = msg[off:off + rate]
        for i in range(rate // 8):
            st[i % 5][i // 5] ^= int.from_bytes(blk[i * 8:(i + 1) * 8], "little")
        f(st)
    return b"".join(st[i % 5][i // 5].to_bytes(8, "little") for i in range(4))


def lookup(topic):
    url = f"https://www.4byte.directory/api/v1/event-signatures/?hex_signature={topic}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r).get("results", [])


def main(path, topics):
    table = json.load(open(path))
    for t in topics:
        cands = []
        try:
            cands = lookup(t)
        except Exception as e:
            print(f"{t}: lookup failed {e}", flush=True)
            continue
        hit = None
        for c in cands:
            sig = c["text_signature"]
            if "0x" + keccak256(sig.encode()).hex() == t:
                hit = sig
                break
        if hit:
            table[t] = {"sig": hit, "src": "4byte:verified"}
            print(f"{t} -> {hit}  (keccak verified)", flush=True)
        else:
            print(f"{t} -> NO VERIFIED MATCH ({len(cands)} candidates)", flush=True)
        time.sleep(0.4)
    json.dump(table, open(path, "w"), indent=1, sort_keys=True)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
