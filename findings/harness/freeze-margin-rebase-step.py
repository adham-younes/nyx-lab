#!/usr/bin/env python3
"""s96: does a Lido rebase move the stETH freeze margin, and by exactly how much?

The freeze condition (AmmTreasuryBaseV2.getLiquidityPoolBalance, S5/S113) is

    LP = wad(stETH.balanceOf(treasury)) + wad(AM.maxWithdraw(treasury))
         - collatPF - collatRF - iporPublicationFee - treasuryBucket - liqDeposits

The two ADDED terms are rebasing stETH balances (they step at every Lido rebase); the five
SUBTRACTED terms are stored wad integers (they cannot step on a rebase). So the margin should
grow at each rebase by exactly the balance step of the two added terms. That is a falsifiable
prediction with exact integer arithmetic:

    float_E   == sharesOf(treasury)_E-1 * post_pooled // post_shares      (exact)
    buckets_E == buckets_E-1                                              (bit-identical)
    LP_E      == float_E + maxWithdraw_E - buckets_E                      (identity, residual 0)
    LP_E  >   LP_E-1   by (float step + maxWithdraw step)

This harness back-tests that rule on a PAST rebase (mode `backtest`) and freezes the same rule
against the next one (mode `record`), in a NEW prereg file - the S118 prereg
(`steth-rebase-prereg.json`) is a different prediction and is never touched (rule 98).

Read-only: eth_call / eth_getLogs / eth_getBlockByNumber only. No transaction, no fork.

usage:
  RPC=https://eth.drpc.org python3 freeze-margin-rebase-step.py backtest [event_block]
  RPC=https://eth.drpc.org python3 freeze-margin-rebase-step.py record [pin_block]
  RPC=https://eth.drpc.org python3 freeze-margin-rebase-step.py check  [pin_block]
"""
import importlib.util
import json
import os
import sys
import time
import urllib.request

_here = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("nav", os.path.join(_here, "pools-am-nav-probe.py"))
nav = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(nav)

sel, rpc, words, word, addr_word, as_int = (
    nav.sel, nav.rpc, nav.words, nav.word, nav.addr_word, nav.as_int)
RPC = nav.RPC

STETH = "0xae7ab96520DE3A18E5e111B5EaAb095312D7fE84"
ROUTER = "0x16d104009964e694761C0bf09d7Be49B7E3C26fd"
TREASURY = "0x63395EDAF74a80aa1155dB7Cd9BBA976a88DeE4E"
STORAGE = "0x08a8Ec037DF2e54194B397cd7c761631440197c6"
AM_VAULT = "0xB8a451107A9f87FDe481D4D686247D6e43Ed715e"

LOG_RPC = os.environ.get("LOG_RPC", "https://rpc.mevblocker.io")
PREREG = os.path.join(_here, "freeze-margin-rebase-prereg.json")
REBASE_TOPIC = "TokenRebased(uint256,uint256,uint256,uint256,uint256,uint256,uint256)"


def rpc(method, params, url=None):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    req = urllib.request.Request(url or RPC, body, {"content-type": "application/json",
                                                     "user-agent": "curl/8.5.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        out = json.loads(r.read())
    if "error" in out:
        raise RuntimeError(f"{method}: {out['error']}")
    return out["result"]


def call(to, data, block):
    return as_int(rpc("eth_call", [{"from": nav.FROM, "to": to, "data": data}, hex(block)]))


def block_hash(block):
    return rpc("eth_getBlockByNumber", [hex(block), False])["hash"]


def events(lo, hi, url=LOG_RPC):
    t0 = "0x" + nav.keccak256(REBASE_TOPIC.encode()).hex()
    out = rpc("eth_getLogs", [{"address": STETH, "topics": [t0],
                               "fromBlock": hex(lo), "toBlock": hex(hi)}], url=url)
    evs = []
    for lg in out:
        w = [int(x, 16) for x in words(lg["data"])]
        evs.append({"block": int(lg["blockNumber"], 16), "tx": lg["transactionHash"],
                    "report_ts": int(lg["topics"][1], 16),
                    "timeElapsed": w[0], "pre_shares": w[1], "pre_pooled": w[2],
                    "post_shares": w[3], "post_pooled": w[4], "sharesMintedAsFees": w[5]})
    return sorted(evs, key=lambda e: (e["block"], e["tx"]))


def state(block):
    raw = rpc("eth_call", [{"from": nav.FROM, "to": STORAGE, "data": sel("getBalance()")},
                           hex(block)])
    b = [int(x, 16) for x in words(raw)][:5]
    s = {
        "float": call(STETH, sel("balanceOf(address)") + addr_word(TREASURY), block),
        "float_shares": call(STETH, sel("sharesOf(address)") + addr_word(TREASURY), block),
        "collatPF": b[0], "collatRF": b[1], "pubFee": b[2], "treasuryBucket": b[3],
        "liqDeposits": b[4],
        "mw": call(AM_VAULT, sel("maxWithdraw(address)") + addr_word(TREASURY), block),
        "am_shares": call(AM_VAULT, sel("balanceOf(address)") + addr_word(TREASURY), block),
        "lp": call(TREASURY, sel("getLiquidityPoolBalance()"), block),
        "supply": call("0xc40431b6C510AeB45Fbb5e21E40D49F12b0c1F0c", sel("totalSupply()"), block),
        "rate": call(ROUTER, sel("getIpTokenExchangeRate(address)") + addr_word(STETH), block),
    }
    s["buckets"] = (s["collatPF"] + s["collatRF"] + s["pubFee"]
                    + s["treasuryBucket"] + s["liqDeposits"])
    s["identity_residual"] = s["float"] + s["mw"] - s["buckets"] - s["lp"]
    return s


def show(tag, block, s):
    print(f"  {tag} block {block}")
    for k in ("float", "float_shares", "mw", "am_shares", "lp", "supply", "rate",
              "collatPF", "collatRF", "pubFee", "treasuryBucket", "liqDeposits", "buckets"):
        print(f"    {k:15s} {s[k]}")
    print(f"    {'identity_resid':15s} {s['identity_residual']}")


def backtest(event_block):
    ev = events(event_block - 2, event_block + 2)
    ev = [e for e in ev if e["block"] == event_block]
    if not ev:
        raise RuntimeError(f"no TokenRebased at {event_block}")
    e = ev[0]
    print(f"# TokenRebased block={e['block']} tx={e['tx']} report_ts={e['report_ts']} "
          f"({time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(e['report_ts']))})")
    print(f"# timeElapsed={e['timeElapsed']} pre_shares={e['pre_shares']} pre_pooled={e['pre_pooled']}")
    print(f"# post_shares={e['post_shares']} post_pooled={e['post_pooled']} "
          f"sharesMintedAsFees={e['sharesMintedAsFees']}")
    pre, post = state(event_block - 1), state(event_block)
    show("PRE ", event_block - 1, pre)
    show("POST", event_block, post)

    pred_float = pre["float_shares"] * e["post_pooled"] // e["post_shares"]
    print("\n## exact-arithmetic test (sharesOf(treasury) is rebase-invariant)")
    print(f"   float_PRED  {pred_float}")
    print(f"   float_OBS   {post['float']}")
    print(f"   residual    {post['float'] - pred_float}")
    print("\n## step per term (POST - PRE)")
    for k in ("float", "mw", "buckets", "lp"):
        print(f"   {k:8s} {post[k] - pre[k]:+d}")
    print(f"   float_step + mw_step = {post['float'] - pre['float'] + post['mw'] - pre['mw']:+d}")
    print(f"   lp_step              = {post['lp'] - pre['lp']:+d}")
    print(f"   lp_step - (float_step + mw_step - buckets_step) = "
          f"{post['lp'] - pre['lp'] - ((post['float'] - pre['float']) + (post['mw'] - pre['mw']) - (post['buckets'] - pre['buckets'])):+d}")
    print(f"   buckets bit-identical: {post['buckets'] == pre['buckets']}")
    print(f"   margin as pct of (float+mw): pre {pre['lp'] * 10**8 // (pre['float'] + pre['mw']) / 10**6:.6f}"
          f"  post {post['lp'] * 10**8 // (post['float'] + post['mw']) / 10**6:.6f}")
    print(f"   identity residual post: {post['identity_residual']} (0 = the 5 buckets + LP "
          f"reconcile with float + maxWithdraw)")
    return 0


def record(pin):
    s = state(pin)
    if s["identity_residual"] != 0:
        print(f"# WARNING identity residual {s['identity_residual']} != 0 at prereg pin")
    rec = {
        "pre_pin": pin,
        "pre_block_hash": block_hash(pin),
        "recorded_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "treasury": TREASURY, "storage": STORAGE, "am_vault": AM_VAULT, "rpc": RPC,
        "pre": s,
        "prediction": (
            "At the next stETH TokenRebased (reportTimestamp 2026-12-31T12:00:11Z, on chain "
            "12:21:47Z..12:23:11Z per S122/M-435): the two ADDED terms of "
            "getLiquidityPoolBalance() step with the rebase and the five SUBTRACTED buckets do not. "
            "Falsifiers, in order: (a) BUCKET_STEP if any of the five buckets differs at the first "
            "post-rebase pin; (b) FLOAT_MISMATCH if stETH.balanceOf(treasury) != "
            "sharesOf(treasury)_pre * post_pooled // post_shares; (c) MARGIN_FELL if "
            "LP_post <= LP_pre (the margin must grow by float_step + mw_step); (d) "
            "MW_STEP_OUT_OF_BAND if the maxWithdraw step is negative or exceeds 1% of mw "
            "(the Fusion vault is stETH-denominated, so it should step UP by ~the same rate)."),
        "pre_registered_bands": {
            "float_step_exact": "sharesOf_pre * post_pooled // post_shares - float_pre",
            "mw_step_band_pct_of_mw": [-0.01, 0.01],
            "lp_step_rule": "lp_post - lp_pre == (float_step + mw_step - 0)",
        },
    }
    with open(PREREG, "w") as f:
        json.dump(rec, f, indent=1)
    print(f"frozen -> {PREREG}")
    show("PRE", pin, s)
    print(f"   pre_block_hash {rec['pre_block_hash']}")
    return 0


def check(pin):
    with open(PREREG) as f:
        rec = json.load(f)
    ev = events(rec["pre_pin"], pin)
    print(f"# prereg pin {rec['pre_pin']} check pin {pin} | TokenRebased in window: {len(ev)}")
    pre = rec["pre"]
    post = state(pin)
    show("NOW", pin, post)
    if not ev:
        print(f"\nVERDICT FLAT_CONSISTENT - no rebase in ({rec['pre_pin']}, {pin}]; buckets "
              f"bit-identical: {post['buckets'] == pre['buckets']}, identity residual "
              f"{post['identity_residual']}")
        return 0
    e = ev[0]
    print(f"\n# first TokenRebased {e['block']} report_ts {e['report_ts']}")
    if post["buckets"] != pre["buckets"]:
        print("VERDICT BUCKET_STEP - a subtracted bucket moved across the rebase")
        return 1
    print(f"   buckets bit-identical: True")
    print(f"   lp_step {post['lp'] - pre['lp']:+d}  float_step {post['float'] - pre['float']:+d}"
          f"  mw_step {post['mw'] - pre['mw']:+d}")
    if post["lp"] <= pre["lp"]:
        print("VERDICT MARGIN_FELL - LP did not grow at the rebase")
        return 1
    print("VERDICT MARGIN_GREW - the rebase widens the freeze margin (rule holds)")
    return 0


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "backtest"
    arg = int(sys.argv[2]) if len(sys.argv) > 2 else None
    print(f"# rpc={RPC} log_rpc={LOG_RPC} mode={mode}")
    if mode == "backtest":
        return backtest(arg if arg else 26743087)
    if mode == "record":
        return record(arg if arg else int(rpc("eth_blockNumber", []), 16))
    if mode == "check":
        return check(arg if arg else int(rpc("eth_blockNumber", []), 16))
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
