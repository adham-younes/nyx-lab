#!/usr/bin/env python3
"""S81 / s54: recover the stETH rate numerator `N` from RAW STORAGE (the legacy era has no working lens).

S80/M-281 left `N` unobtainable below block 23,876,361: every rate getter reverts IPOR_017 in the
predecessor implementation set, so `N = supply * lens_rate / 1e18` cannot be formed, and the identity
band `gap = GLPB - N` (S79 convention) is UNKNOWN for the 156 legacy stETH closes.

This harness reads the AmmStorageEth proxy's storage directly. Identification is differential, not
guesswork: at a head-era pin the lens answers, so N is known; a slot that holds N must equal
GLPB - gap at EVERY pin, and the gaps differ by 12-15 orders between an empty book and a live book.

Read-only: eth_call / eth_getStorageAt / eth_getBlockByNumber only. No transaction, no fork, no gate op.

  python3 legacy-numerator-slot.py probe <blk> [<blk> ...]
  python3 legacy-numerator-slot.py scan  <blk> [maxslot]
  python3 legacy-numerator-slot.py find  <blkA> <blkB> [maxslot]
  python3 legacy-numerator-slot.py apply <slot> <blk> [<blk> ...]

RPC: NYX_RPC (default https://eth.drpc.org; batches are capped at 3 requests by the free plan).
"""
import json
import os
import sys
import time
import urllib.request

from Crypto.Hash import keccak

RPC = os.environ.get("NYX_RPC", "https://eth.drpc.org")
ROUTER = "0x16d104009964e694761C0bf09d7Be49B7E3C26fd"   # IporProtocolRouterProxy (in scope)
STOR = "0x08a8Ec037DF2e54194B397cd7c761631440197c6"     # AmmStorageEthProxy (state owner of the stETH pool)
ST_TRE = "0x63395EDAF74a80aa1155dB7Cd9BBA976a88DeE4E"   # AmmTreasuryEthProxy (in scope)
IPSTETH = "0xc40431b6C510AeB45Fbb5e21E40D49F12b0c1F0c"
STETH = "0xae7ab96520DE3A18E5e111B5EaAb095312D7fE84"

SEL_BOOK = "0x6c2c986e"    # getBalancesForOpenSwap()
SEL_SUPPLY = "0x18160ddd"  # totalSupply()


def sel(sig):
    k = keccak.new(digest_bits=256)
    k.update(sig.encode())
    return "0x" + k.hexdigest()[:8]


def word(v):
    return f"{v:064x}"


def addr_word(a):
    return a.lower().replace("0x", "").rjust(64, "0")


def _post(payload, tries=4):
    body = json.dumps(payload).encode()
    req = urllib.request.Request(RPC, body, {"content-type": "application/json",
                                             "user-agent": "nyx-readonly/1.0"})
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                res = json.load(r)
            if isinstance(res, list):
                return res
            return [res]
        except Exception:
            if attempt == tries - 1:
                raise
            time.sleep(1.5 * (attempt + 1))


def rpc(method, params):
    res = _post({"jsonrpc": "2.0", "id": 1, "method": method, "params": params})[0]
    if "result" not in res:
        raise RuntimeError(f"{method}: {res.get('error')}")
    return res["result"]


def call(to, data, blk):
    try:
        return rpc("eth_call", [{"to": to, "data": data}, hex(blk)])
    except RuntimeError as e:
        return f"REVERT {e}"


def slots_batch(slots, blk):
    """Read many storage slots, 3 requests per POST (drpc free-plan cap)."""
    out = {}
    for i in range(0, len(slots), 3):
        chunk = slots[i:i + 3]
        payload = [{"jsonrpc": "2.0", "id": j, "method": "eth_getStorageAt",
                    "params": [STOR, hex(s), hex(blk)]} for j, s in enumerate(chunk)]
        for j, res in enumerate(_post(payload)):
            if "result" not in res:
                raise RuntimeError(f"slot {chunk[j]}: {res.get('error')}")
            out[chunk[j]] = int(res["result"], 16)
    return out


def book(blk):
    raw = call(STOR, SEL_BOOK, blk)
    if not isinstance(raw, str) or raw in ("0x", "") or raw.startswith("REVERT"):
        return None
    return [int(raw[2 + 64 * i: 2 + 64 * (i + 1)], 16) for i in range(4)]


def state(blk):
    glpb = call(ST_TRE, sel("getLiquidityPoolBalance()"), blk)
    sup = call(IPSTETH, SEL_SUPPLY, blk)
    rate = call(ROUTER, sel("getIpTokenExchangeRate(address)") + addr_word(STETH), blk)
    d = {"blk": blk, "book": book(blk)}
    d["glpb"] = None if not isinstance(glpb, str) or glpb.startswith("REVERT") else int(glpb, 16)
    d["supply"] = None if not isinstance(sup, str) or sup.startswith("REVERT") else int(sup, 16)
    d["rate"] = None if not isinstance(rate, str) or rate.startswith("REVERT") else int(rate, 16)
    d["n"] = None
    if d["supply"] is not None and d["rate"] is not None:
        d["n"] = d["supply"] * d["rate"] // 10 ** 18
    d["gap"] = None
    if d["glpb"] is not None and d["n"] is not None:
        d["gap"] = d["glpb"] - d["n"]
    return d


def fmt_book(b):
    return "None" if b is None else "(" + ",".join(f"{w / 1e18:g}" for w in b) + ")"


def cmd_probe(blocks):
    for blk in blocks:
        s = state(blk)
        band = ""
        if s["gap"] is not None:
            band = "EMPTY-TIGHT" if abs(s["gap"]) <= 100 else "STALE"
        print(f"blk {blk} book={fmt_book(s['book'])} glpb={s['glpb']} supply={s['supply']} "
              f"rate={s['rate']} N={s['n']} gap={s['gap']} {band}")


def cmd_scan(blk, maxslot=96):
    s = state(blk)
    print(f"# blk {blk} glpb={s['glpb']} N={s['n']} gap={s['gap']} book={fmt_book(s['book'])}")
    vals = slots_batch(list(range(maxslot + 1)), blk)
    for slot, v in vals.items():
        if v:
            tag = ""
            if s["n"] is not None:
                if v == s["n"]:
                    tag = "  <== == N"
                elif s["glpb"] is not None and abs(v - s["glpb"]) <= 100:
                    tag = "  <== ~= GLPB"
            print(f"slot {slot:>3} 0x{v:064x} {v}{tag}")


def candidates(maxbase=96):
    """Direct slots 0..maxbase plus mapping(address=>T) bases at each of those slots (+0..3 words)."""
    out = {}
    for s in range(maxbase + 1):
        out[s] = f"direct {s}"
    for s in range(maxbase + 1):
        k = keccak.new(digest_bits=256)
        k.update(bytes.fromhex(addr_word(STETH)) + bytes.fromhex(word(s)))
        base = int(k.hexdigest(), 16)
        for off in range(4):
            out.setdefault(base + off, f"map(stETH)@{s}+{off}")
    return out


def cmd_find(blk_a, blk_b, maxbase=96):
    sa, sb = state(blk_a), state(blk_b)
    for tag, s in (("A", sa), ("B", sb)):
        print(f"# {tag} blk {s['blk']} glpb={s['glpb']} supply={s['supply']} rate={s['rate']} "
              f"N={s['n']} gap={s['gap']} book={fmt_book(s['book'])}")
    if sa["n"] is None or sb["n"] is None:
        print("# need a pin where the lens answers (head era) on BOTH pins")
        return
    cand = candidates(maxbase)
    slots = list(cand)
    va = slots_batch(slots, blk_a)
    vb = slots_batch(slots, blk_b)
    hits = [s for s in slots if va[s] == sa["n"] and vb[s] == sb["n"]]
    print(f"# candidate slots tested: {len(slots)} ({maxbase + 1} direct + mapping bases)")
    print(f"# exact matches on both pins: {len(hits)}")
    for s in hits:
        print(f"MATCH slot {s} ({cand[s]}) value={va[s]}")
    near = [s for s in slots if s not in hits and abs(va[s] - sa["n"]) <= 10 ** 12]
    for s in near[:10]:
        print(f"near  slot {s} ({cand[s]}) A={va[s]} (A-N={va[s] - sa['n']}) B={vb[s]} (B-N={vb[s] - sb['n']})")


def cmd_apply(slot, blocks):
    for blk in blocks:
        s = state(blk)
        v = slots_batch([slot], blk)[slot]
        gap = None if s["glpb"] is None else s["glpb"] - v
        band = ""
        if gap is not None:
            band = "EMPTY-TIGHT" if abs(gap) <= 100 else "STALE"
        print(f"blk {blk} slot{slot}={v} glpb={s['glpb']} supply={s['supply']} "
              f"lens_rate={s['rate']} lens_N={s['n']} slot_gap={gap} {band} book={fmt_book(s['book'])}")


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    mode = argv[1]
    if mode == "probe":
        cmd_probe([int(x) for x in argv[2:]])
    elif mode == "scan":
        blk = int(argv[2])
        cmd_scan(blk, int(argv[3]) if len(argv) > 3 else 96)
    elif mode == "find":
        cmd_find(int(argv[2]), int(argv[3]), int(argv[4]) if len(argv) > 4 else 96)
    elif mode == "apply":
        cmd_apply(int(argv[2], 0), [int(x) for x in argv[3:]])
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
