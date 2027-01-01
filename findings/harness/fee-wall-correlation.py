#!/usr/bin/env python3
"""s117: does the withdraw fee track the lane's wall, or is it independent of it?

S142/M-509 dated 32 withdraw-fee moves inside [26,700,000, 26,754,323] and S143/M-513
showed the stETH lane's share cap mw FALLS at a constant signed rate.  Neither tick read
the LANE STATE at the blocks where the fee actually moved, so "the operator moves the fee
to relieve the wall" was never testable.  This probe reads one row per move:

    block, fee(read at that block), and for each lane: idle, mw, model, f*, gap

    idle  = asset.balanceOf(AM)                  (liquidity the vault actually holds)
    mw    = AM.maxWithdraw(treasury)             (ERC-4626 share cap, = NAV)
    model = ceil(idle*1e18/(1e18-fee))           (S94/M-339 bound; X_obs == model when
                                                  the lane is liquidity-bound)
    f*    = smallest fee with model >= mw        (S110 crossing; fee < f* => liquidity binds)
    gap   = model - mw                           (<0 liquidity binds => X_obs = model,
                                                  >0 share cap binds => X_obs = mw; measured
                                                  at s116: stETH gap -29.1e18 liquidity-bound,
                                                  USDC gap -79.2e9 but mw-payable, an
                                                  established residual, see M-515)

The falsifiable statement is "the fee is set in response to the lane's state".  The lane
state variables used as predictors are the ones that do NOT contain the fee: idle, mw, f*.
`gap` DOES contain the fee (model is a function of it) and is printed for context only --
correlating fee against gap would be an identity, not a measurement (rule 153).

CONTROL FOR THE TIME TREND: mw drifts with NAV and f* is built from mw, so both are
collinear with the block number.  A raw fee~f* correlation therefore cannot separate
"tracks the wall" from "tracks the calendar".  The probe prints the raw Spearman AND the
partial Spearman of fee vs predictor controlling for block (rank-residualisation), which
is the decisive number: if the partial correlation collapses, the wall adds nothing.

Statistics: Spearman rank correlation + a 20,000-shuffle permutation p-value, plus the
count of moves where the fee fell while the lane's wall (mw - model at the PREVIOUS row's
fee) widened.  A permutation test is used because n=32 with no distributional assumption.

Read-only: eth_call only.  No transaction, no fork, no gate op.
usage: RPC=https://eth.drpc.org python3 fee-wall-correlation.py [series-file]
       (default series: findings/snapshots/s115-20270101T0222Z/fee-series-corrected.txt)
"""
import importlib.util
import os
import random
import re
import sys

_here = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("nav", os.path.join(_here, "pools-am-nav-probe.py"))
nav = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(nav)
sel, call, as_int, word, addr_word = nav.sel, nav.call, nav.as_int, nav.word, nav.addr_word
nav.RPC = os.environ.get("RPC", "https://eth.drpc.org")

WITHDRAW_MANAGER = "0xad88f84c152f9a65f71472235f9e8f3f63abee79"
WAD = 10 ** 18

POOLS = {
    "stETH": ("0xae7ab96520DE3A18E5e111B5EaAb095312D7fE84",
              "0xb8a451107a9f87fde481d4d686247d6e43ed715e",
              "0x63395EDAF74a80aa1155dB7Cd9BBA976a88DeE4E"),
    "USDC": ("0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48",
             "0x43Ee0243eA8CF02f7087d8B16C8D2007CC9c7cA2",
             "0x137000352B4ed784e8fa8815d225c713AB2e7Dc9"),
}

DEFAULT_SERIES = os.path.join(_here, "..", "snapshots", "s115-20270101T0222Z",
                              "fee-series-corrected.txt")


def model_bound(fee, idle):
    if fee >= WAD:
        return None
    return -(-idle * WAD // (WAD - fee))


def crossing_fee(idle, mw):
    """smallest fee with ceil(idle/(1-fee)) >= mw"""
    if idle >= mw:
        return 0
    lo, hi = 0, WAD - 1
    while lo < hi:
        mid = (lo + hi) // 2
        if model_bound(mid, idle) >= mw:
            hi = mid
        else:
            lo = mid + 1
    return lo


def read_moves(path):
    rows = []
    pat = re.compile(r"^\s+(\d+) WD_FEE\s+tx=(\S+).*value_after=(\d+)")
    for line in open(path):
        m = pat.match(line)
        if m:
            rows.append((int(m.group(1)), m.group(2), int(m.group(3))))
    return rows


def lane_row(asset, am, tre, block, fee):
    idle = as_int(call(asset, sel("balanceOf(address)") + addr_word(am), block))
    mw = as_int(call(am, sel("maxWithdraw(address)") + addr_word(tre), block))
    model = model_bound(fee, idle)
    fstar = crossing_fee(idle, mw) if mw else None
    return idle, mw, model, fstar


def ranks(xs):
    order = sorted(range(len(xs)), key=lambda i: xs[i])
    r = [0.0] * len(xs)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and xs[order[j + 1]] == xs[order[i]]:
            j += 1
        avg = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            r[order[k]] = avg
        i = j + 1
    return r


def pearson(xs, ys):
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    num = sum((a - mx) * (b - my) for a, b in zip(xs, ys))
    dx = sum((a - mx) ** 2 for a in xs) ** 0.5
    dy = sum((b - my) ** 2 for b in ys) ** 0.5
    if dx == 0 or dy == 0:
        return None
    return num / (dx * dy)


def spearman(xs, ys, shuffles=20000, seed=117):
    rx, ry = ranks(xs), ranks(ys)
    rho = pearson(rx, ry)
    if rho is None:
        return None, None, None
    rnd = random.Random(seed)
    ry_shuf = list(ry)
    hits = 0
    for _ in range(shuffles):
        rnd.shuffle(ry_shuf)
        r = pearson(rx, ry_shuf)
        if r is not None and abs(r) >= abs(rho) - 1e-12:
            hits += 1
    return rho, hits / shuffles, shuffles


def partial_spearman(xs, ys, zs, shuffles=20000, seed=117):
    """Spearman of x,y after removing each one's rank-regression on rank(z), with a
    permutation p-value obtained by shuffling y against the SAME z (so the control is
    held fixed and only the pairing is destroyed)."""
    rx, ry, rz = ranks(xs), ranks(ys), ranks(zs)
    def resid(r):
        n = len(r)
        mz = sum(rz) / n
        mr = sum(r) / n
        num = sum((a - mz) * (b - mr) for a, b in zip(rz, r))
        den = sum((a - mz) ** 2 for a in rz)
        if den == 0:
            return None
        b = num / den
        return [bi - (mr + b * (ai - mz)) for ai, bi in zip(rz, r)]
    ex, ey = resid(rx), resid(ry)
    if ex is None or ey is None:
        return None, None
    rho = pearson(ex, ey)
    if rho is None:
        return None, None
    rnd = random.Random(seed)
    ry_s = list(ry)
    hits = 0
    for _ in range(shuffles):
        rnd.shuffle(ry_s)
        ey_s = resid(ry_s)
        r = pearson(ex, ey_s) if ey_s is not None else None
        if r is not None and abs(r) >= abs(rho) - 1e-12:
            hits += 1
    return rho, hits / shuffles


def main():
    series = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_SERIES
    moves = read_moves(series)
    print(f"# fee-wall-correlation rpc={nav.RPC} series={os.path.relpath(series)} moves={len(moves)}")
    if not moves:
        print("UNMEASURED no WD_FEE rows parsed (rule 102)")
        return 1

    # calibration: the s116 baseline pin must reproduce to the wei
    cal_block, cal_fee = 26754500, 9271774321361920
    fee_cal = as_int(call(WITHDRAW_MANAGER, sel("getWithdrawFee()"), cal_block))
    st = lane_row(*POOLS["stETH"], cal_block, fee_cal)
    print(f"# CALIBRATION block={cal_block} fee={fee_cal} (series says {cal_fee}) "
          f"stETH idle={st[0]} mw={st[1]} model={st[2]} gap={st[2]-st[1]}")
    ok_cal = (fee_cal == cal_fee and st[0] == 2253863002827023955
              and st[1] == 31422562980882542776 and st[2] == 2274955880340597205
              and st[2] < st[1])
    print(f"# CALIBRATION {'MATCHES s116/M-515 to the wei' if ok_cal else 'MISMATCH -> rows below are suspect'}")

    rows = []
    for (block, tx, fee_ev) in moves:
        fee = as_int(call(WITHDRAW_MANAGER, sel("getWithdrawFee()"), block))
        rec = {"block": block, "tx": tx, "fee_ev": fee_ev, "fee": fee}
        for name, (asset, am, tre) in POOLS.items():
            idle, mw, model, fstar = lane_row(asset, am, tre, block, fee)
            rec[name] = {"idle": idle, "mw": mw, "model": model, "fstar": fstar}
        rows.append(rec)
        s, u = rec["stETH"], rec["USDC"]
        print(f"{block} fee={fee} ({fee/1e16:.6f}%) wit={'SAME' if fee == fee_ev else 'DIFF'}"
              f" | stETH idle={s['idle']} mw={s['mw']} model={s['model']} gap={s['model']-s['mw']}"
              f" f*={s['fstar']} d*={(s['fstar']-fee)/1e16:+.6f}pp"
              f" | USDC idle={u['idle']} mw={u['mw']} model={u['model']} gap={u['model']-u['mw']}"
              f" f*={u['fstar']} d*={(u['fstar']-fee)/1e16:+.6f}pp")

    print("\n# SUMMARY (predictors do NOT contain the fee; gap/model/f* do)")
    fees = [r["fee"] for r in rows]
    blocks = [r["block"] for r in rows]
    print(f"moves={len(rows)} distinct_fee_values={len(set(fees))} "
          f"range=[{min(fees)} ({min(fees)/1e16:.6f}%), {max(fees)} ({max(fees)/1e16:.6f}%)]")
    print(f"fee_read_at_block == event value_after on {sum(1 for r in rows if r['fee'] == r['fee_ev'])}/{len(rows)} rows")
    for name in POOLS:
        idles = [r[name]["idle"] for r in rows]
        mws = [r[name]["mw"] for r in rows]
        fstars = [r[name]["fstar"] for r in rows]
        print(f"\n== {name}")
        print(f"   idle  distinct={len(set(idles))} first={idles[0]} last={idles[-1]} "
              f"min={min(idles)} max={max(idles)}")
        print(f"   mw    distinct={len(set(mws))} first={mws[0]} last={mws[-1]}")
        for label, xs in (("idle", idles), ("mw", mws), ("f*", fstars), ("block", blocks)):
            rho, p, n = spearman(fees, xs)
            if rho is None:
                print(f"   spearman(fee, {label:5}) = UNDEFINED (degenerate: no variation)")
            else:
                print(f"   spearman(fee, {label:5}) = {rho:+.4f}  permutation p={p:.4f} ({n} shuffles)")
        # direction test: a fee move that relieves the treasury must RAISE X (= model), i.e.
        # the operator must RAISE the fee.  Count sign agreement between dfee and dmodel.
        agree = 0
        dis = 0
        for a, b in zip(rows, rows[1:]):
            dfee = b["fee"] - a["fee"]
            dmod = b[name]["model"] - a[name]["model"]
            if dfee == 0:
                continue
            if (dfee > 0) == (dmod > 0):
                agree += 1
            else:
                dis += 1
        print(f"   consecutive pairs: sign(dfee)==sign(dmodel) {agree}, opposite {dis}"
              f"  (mechanical: model rises iff fee rises at constant idle)")
        idle_changes = sum(1 for a, b in zip(rows, rows[1:]) if b[name]["idle"] != a[name]["idle"])
        print(f"   idle changed on {idle_changes}/{len(rows)-1} consecutive pairs"
              f"  (a wall-tracking setter must react to these)")
        for label, xs in (("idle", idles), ("mw", mws), ("f*", fstars)):
            pr, pp = partial_spearman(fees, xs, blocks)
            if pr is None:
                print(f"   partial spearman(fee, {label:5} | block) = UNDEFINED")
            else:
                print(f"   partial spearman(fee, {label:5} | block) = {pr:+.4f}"
                      f"  permutation p={pp:.4f}")
    print("\n# MAGNITUDE: what the fee's ENTIRE observed band can do to the treasury's exit")
    fmin, fmax = min(fees), max(fees)
    for name in POOLS:
        worst = 0
        for r in rows:
            idle = r[name]["idle"]
            swing = model_bound(fmax, idle) - model_bound(fmin, idle)
            wall = r[name]["mw"] - model_bound(fmax, idle)
            worst = max(worst, swing)
        wall = rows[-1][name]["mw"] - model_bound(fmax, rows[-1][name]["idle"])
        print(f"   {name}: the fee's full band [{fmin} , {fmax}] raises X by at most {worst} wei"
              f" ({worst/1e18:.9f} 18dp units) at the row's own idle; wall mw-model at the"
              f" last row = {wall} wei => the whole band is {100.0*worst/wall:.4f}% of the wall")
        print(f"   {name}: d* = f*-fee over the 32 rows: min={min(r[name]['fstar']-r['fee'] for r in rows)/1e16:+.6f}pp"
              f" max={max(r[name]['fstar']-r['fee'] for r in rows)/1e16:+.6f}pp")

    fell = sum(1 for a, b in zip(fees, fees[1:]) if b < a)
    rose = sum(1 for a, b in zip(fees, fees[1:]) if b > a)
    print(f"\nfee moves: {rose} up, {fell} down, {len(fees)-1-rose-fell} flat")
    return 0


if __name__ == "__main__":
    sys.exit(main())
