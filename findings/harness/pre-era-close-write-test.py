#!/usr/bin/env python3
"""S78: WHAT makes the stETH rate numerator N get WRITTEN at a swap close?

S77/M-265 measured that at 5 of the 6 closes in the era 24.4M-24.9M the numerator
N = supply*rate/1e18 is CARRIED (dN at the close == the neighbour drift, 1e10-5e11 wad)
and at exactly one close (swap 169 @24,598,197) N is WRITTEN (dN = -9.64e15 wad).
The "book empties" rule was refuted (swap 172 empties the book, N carried).

This probe tabulates, for every close in a window, the covariates that could decide a
write, and tests each candidate rule out of sample:

    dN, dGLPB, sign(dGLPB), dAM_maxWithdraw, dAM_value, book -> (0,0,0,0)?

Rules tested:
  R-book   write <=> getBalancesForOpenSwap() -> (0,0,0,0)      (refuted in era)
  R-out    write <=> close REMOVES treasury funds (dGLPB < 0 and |dGLPB| >> drift)
  R-am     write <=> the close moves funds in/out of the AM vault (|dAM| >> drift)
  R-amin0  write <=> AM exposure returns to zero (maxWithdraw - 0 or shares burned out)

Read-only: eth_getLogs / eth_call / eth_blockNumber. No tx, no fork, no gate op.

  RPC_LOGS=https://rpc.mevblocker.io RPC_CALL=https://eth.drpc.org \
    python3 pre-era-close-write-test.py <fromBlock> <toBlock> [--era]

--era re-measures the six era closes of S77/M-263 instead of scanning a window.
"""
import importlib.util
import json
import os
import sys

_SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "era-close-gap-census.py")
_spec = importlib.util.spec_from_file_location("ecg", _SRC)
ecg = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ecg)

RPC_CALL = os.environ.get("RPC_CALL", "https://eth.drpc.org")
ROUTER = ecg.ROUTER
STETH = ecg.STETH
IPSTETH = ecg.IPSTETH
ST_TRE = ecg.ST_TRE
ST_AM = "0xB8a451107A9f87FDe481D4D686247D6e43Ed715e"
ERA_CLOSES = [24439473, 24448850, 24598197, 24820225, 24848437, 24848568]

sel, aw = ecg.sel, ecg.aw
W18 = 10 ** 18


def post_batch(reqs):
    """eth_call batch; returns {id: [words]|None}. drpc free plan caps a batch at 3."""
    out = {}
    for i in range(0, len(reqs), 3):
        chunk = reqs[i:i + 3]
        res = ecg.post(RPC_CALL, chunk)
        if isinstance(res, dict):
            res = [res]
        for r in res:
            rid = r.get("id")
            out[rid] = ecg_words(r.get("result"))
    return out


def ecg_words(r):
    if not isinstance(r, str) or not r.startswith("0x") or len(r) < 66:
        return None
    return [int(r[2 + 64 * k:2 + 64 * (k + 1)], 16) for k in range((len(r) - 2) // 64)]


S_TOTALSUPPLY = sel("totalSupply()")
S_RATE = sel("getIpTokenExchangeRate(address)")
S_GLPB = sel("getLiquidityPoolBalance()")
S_MAXW = sel("maxWithdraw(address)")
S_BALOF = sel("balanceOf(address)")
S_CONV = sel("convertToAssets(uint256)")
S_BOOK = sel("getBalancesForOpenSwap()")
TRE_W = aw(ST_TRE)


def build_requests(blocks):
    reqs = []
    for b in blocks:
        blk = hex(b)
        reqs += [
            {"jsonrpc": "2.0", "id": f"{b}:supply", "method": "eth_call",
             "params": [{"to": IPSTETH, "data": S_TOTALSUPPLY}, blk]},
            {"jsonrpc": "2.0", "id": f"{b}:rate", "method": "eth_call",
             "params": [{"to": ROUTER, "data": S_RATE + aw(STETH)}, blk]},
            {"jsonrpc": "2.0", "id": f"{b}:glpb", "method": "eth_call",
             "params": [{"to": ST_TRE, "data": S_GLPB}, blk]},
            {"jsonrpc": "2.0", "id": f"{b}:maxw", "method": "eth_call",
             "params": [{"to": ST_AM, "data": S_MAXW + TRE_W}, blk]},
            {"jsonrpc": "2.0", "id": f"{b}:shares", "method": "eth_call",
             "params": [{"to": ST_AM, "data": S_BALOF + TRE_W}, blk]},
            {"jsonrpc": "2.0", "id": f"{b}:book", "method": "eth_call",
             "params": [{"to": ST_TRE, "data": S_BOOK}, blk]},
        ]
    return reqs


def snapshot_blocks(blocks):
    raw = post_batch(build_requests(blocks))
    snaps = {}
    for b in blocks:
        sup, rate, glpb = raw.get(f"{b}:supply"), raw.get(f"{b}:rate"), raw.get(f"{b}:glpb")
        if not sup or not rate or not glpb:
            continue
        shares = raw.get(f"{b}:shares")
        shares = shares[0] if shares else None
        book = raw.get(f"{b}:book")
        snaps[b] = {
            "blk": b,
            "supply": sup[0],
            "rate": rate[0],
            "glpb": glpb[0],
            "N": sup[0] * rate[0] // W18,
            "am_maxw": (raw.get(f"{b}:maxw") or [None])[0],
            "am_shares": shares,
            "book": book[:4] if book and len(book) >= 4 else None,
        }
    # AM value = shares * totalAssets / totalSupply, fetched per block in a second pass
    conv = []
    for b, s in snaps.items():
        if s["am_shares"] is not None:
            conv.append({"jsonrpc": "2.0", "id": f"{b}:conv", "method": "eth_call",
                         "params": [{"to": ST_AM, "data": S_CONV + f"{s['am_shares']:064x}"},
                                    hex(b)]})
    if conv:
        raw2 = post_batch(conv)
        for b, s in snaps.items():
            v = raw2.get(f"{b}:conv")
            s["am_value"] = v[0] if v else None
    return snaps


def analyse(close_blocks, label):
    need = sorted({b + d for b in close_blocks for d in (-2, -1, 0, 1)})
    snaps = snapshot_blocks(need)
    print(f"\n=== {label}: {len(close_blocks)} closes, snapshot blocks {need[0]}..{need[-1]} ===")
    header = ("block        swap_write  dN(centre)          dGLPB              sign  "
              "dAM_maxw           dAM_value          book->empty")
    print(header)
    rows = []
    for b in close_blocks:
        if any(x not in snaps for x in (b - 2, b - 1, b, b + 1)):
            print(f"{b}  ! missing snapshot")
            continue
        m2, m1, c0, p1 = snaps[b - 2], snaps[b - 1], snaps[b], snaps[b + 1]
        dn1 = m1["N"] - m2["N"]
        dn2 = c0["N"] - m1["N"]
        dn3 = p1["N"] - c0["N"]
        neighbour = max(abs(dn1), abs(dn3), 1)
        ratio = abs(dn2) / neighbour
        written = ratio >= 100  # accrual drift vs a real write differ by >=5 orders
        dglpb = c0["glpb"] - m1["glpb"]
        dam_maxw = (c0["am_maxw"] - m1["am_maxw"]
                    if c0["am_maxw"] is not None and m1["am_maxw"] is not None else None)
        dam_val = (c0["am_value"] - m1["am_value"]
                   if c0.get("am_value") is not None and m1.get("am_value") is not None else None)
        book_empty = c0["book"] == [0, 0, 0, 0]
        row = dict(block=b, written=written, ratio=ratio, dn=dn2, dn_nb=neighbour,
                   dglpb=dglpb, dam_maxw=dam_maxw, dam_value=dam_val, book_empty=book_empty,
                   book_after=c0["book"], gap=c0["N"] - c0["glpb"],
                   ratio_ppm=(c0["N"] - c0["glpb"]) * 10 ** 6 // c0["N"])
        rows.append(row)
        print(f"{b}  {str(written):<11} {dn2:>+19d} {dglpb:>+19d} "
              f"{'OUT' if dglpb < 0 else 'in ':>4} "
              f"{str(dam_maxw):>18} {str(dam_val):>18} {str(book_empty):>6}  ratio_x{ratio:.0f}")

    def rule(name, pred):
        hits = sum(1 for r in rows if pred(r) == r["written"])
        print(f"  {name:<26} fits {hits}/{len(rows)}")
        return hits, len(rows)

    print("\n--- candidate rules (fits = prediction == observed write) ---")
    rule("R-book  empty=>write", lambda r: r["book_empty"])
    rule("R-out   dGLPB<0=>write", lambda r: r["dglpb"] < 0)
    rule("R-outbig dGLPB<0 & |dGLPB|>1e15", lambda r: r["dglpb"] < 0 and abs(r["dglpb"]) > 10 ** 15)
    rule("R-am    |dAM_maxw|>1e15", lambda r: (r["dam_maxw"] or 0) != 0 and abs(r["dam_maxw"]) > 10 ** 15)
    rule("R-amany |dAM_maxw|>0", lambda r: (r["dam_maxw"] or 0) != 0)
    rule("R-val   |dAM_value|>1e15", lambda r: r["dam_value"] is not None and abs(r["dam_value"]) > 10 ** 15)

    worst = max(rows, key=lambda r: r["ratio_ppm"]) if rows else None
    if worst:
        print(f"\nmax exit-gap ratio in this set: {worst['ratio_ppm']} ppm at block {worst['block']} "
              f"(fee threshold 5000 ppm)")
    return rows


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if "--era" in sys.argv:
        analyse(ERA_CLOSES, "ERA 24.4M-24.9M (known ground truth: only 24,598,197 writes)")
        return
    lo, hi = int(args[0]), int(args[1])
    print(f"RPC_LOGS={ecg.RPC_LOGS}\nRPC_CALL={RPC_CALL}\nclose scan {lo}..{hi}")
    logs, fails = ecg.batch_logs(lo, hi)
    print(f"getLogs windows failed: {fails}")
    by_block = {}
    for e in logs:
        b = int(e["blockNumber"], 16)
        d = e["data"][2:]
        w = [int(d[i:i + 64], 16) for i in range(0, len(d) - 63, 64)]
        by_block.setdefault(b, []).append({
            "swapId": int(e["topics"][1], 16) if len(e["topics"]) > 1 else None,
            "amount": w[3] if len(w) >= 5 else None,
            "fee": w[4] if len(w) >= 5 else None,
            "tx": e["transactionHash"],
        })
    print(f"CloseSwap logs: {len(logs)} in {len(by_block)} distinct blocks")
    for b in sorted(by_block):
        for c in by_block[b]:
            print(f"  block {b} swapId {c['swapId']} amount {c['amount']} fee {c['fee']} tx {c['tx']}")
    if by_block:
        analyse(sorted(by_block), f"WINDOW {lo}..{hi}")


if __name__ == "__main__":
    main()
