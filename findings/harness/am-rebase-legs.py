#!/usr/bin/env python3
"""s97: WHICH LEG of the AM vault reprices at a Lido rebase - measured, not inferred.

S123/M-437b left one label as INFERRED: "the Fusion PlasmaVault's bulk is not raw stETH, so a
stETH rebase does not reprice its totalAssets; the margin's improvement comes from bucket
dilution, not from the AM leg". The evidence was a step ratio (float +6.3231e-5 vs maxWithdraw
+6.98e-8, three orders of magnitude apart). A ratio is not a decomposition.

This harness decomposes it. For a rebase event E with the protocol's own numbers
(pre_shares, pre_pooled, post_shares, post_pooled), a raw stETH balance B held at E-1 becomes
B*post_pooled//post_shares at E (rule 110: verified to 0 wei on the treasury float). So the
relative step is

    rel = post_pooled/post_shares - pre_pooled/pre_shares            (exact rational)

and ANY observed step `d` on a quantity that is a pure function of raw stETH implies a raw-stETH
exposure

    B_implied = d / rel = d * post_shares * pre_shares
                         / (post_pooled*pre_shares - pre_pooled*post_shares)

PREDICTIONS FROZEN BEFORE THE READ (falsifiable, exact):
  P1  the vault's raw stETH leg (stETH.balanceOf(AM_VAULT)) at E-1 equals B_implied(mw step)
      to within rounding => M-437b CONFIRMED; a mismatch or a zero leg => M-437b REVISED.
  P2  the vault's wstETH share balance is unchanged across E (no transfer, so any step in a
      wstETH-denominated leg comes from wstETH.stEthPerToken(), which itself steps at a rebase).
  P3  if the vault marks wstETH at stEthPerToken(), totalAssets() steps by ~rel * wstETH value;
      if totalAssets() steps only by ~rel * raw-stETH leg, the wstETH leg is marked elsewhere.

Read-only: eth_call / eth_getLogs / eth_getBlockByNumber only. No transaction, no fork.
usage:
  RPC=https://eth.drpc.org python3 am-rebase-legs.py [event_block]
"""
import importlib.util
import json
import os
import sys
import urllib.request
from fractions import Fraction

_here = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("nav", os.path.join(_here, "pools-am-nav-probe.py"))
nav = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(nav)

sel, call, words, as_int, addr_word = nav.sel, nav.call, nav.words, nav.as_int, nav.addr_word
RPC = nav.RPC

STETH = "0xae7ab96520DE3A18E5e111B5EaAb095312D7fE84"
WSTETH = "0x7f39C581F595B53c5cb19bD0b3f8dA6c935E2Ca0"
TREASURY = "0x63395EDAF74a80aa1155dB7Cd9BBA976a88DeE4E"
AM_VAULT = "0xB8a451107A9f87FDe481D4D686247D6e43Ed715e"
LOG_RPC = os.environ.get("LOG_RPC", "https://rpc.mevblocker.io")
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


def find_event(block):
    t0 = "0x" + nav.keccak256(REBASE_TOPIC.encode()).hex()
    out = rpc("eth_getLogs", [{"address": STETH, "topics": [t0],
                               "fromBlock": hex(block - 2), "toBlock": hex(block + 2)}], url=LOG_RPC)
    if len(out) != 1:
        raise RuntimeError(f"expected 1 TokenRebased near {block}, got {len(out)}")
    lg = out[0]
    w = [int(x, 16) for x in words(lg["data"])]
    return {"block": int(lg["blockNumber"], 16), "tx": lg["transactionHash"],
            "report_ts": int(lg["topics"][1], 16), "timeElapsed": w[0],
            "pre_shares": w[1], "pre_pooled": w[2], "post_shares": w[3],
            "post_pooled": w[4], "sharesMintedAsFees": w[5]}


def try_call(to, data, block):
    try:
        return as_int(call(to, data, block))
    except Exception as e:
        return f"ERR:{type(e).__name__}:{str(e)[:80]}"


def legs(block):
    s = {
        "stETH_raw": try_call(STETH, sel("balanceOf(address)") + addr_word(AM_VAULT), block),
        "wstETH_shares": try_call(WSTETH, sel("balanceOf(address)") + addr_word(AM_VAULT), block),
        "wstETH_stEthPerToken": try_call(WSTETH, sel("stEthPerToken()"), block),
        "vault_totalAssets": try_call(AM_VAULT, sel("totalAssets()"), block),
        "vault_totalSupply": try_call(AM_VAULT, sel("totalSupply()"), block),
        "treasury_vault_shares": try_call(AM_VAULT, sel("balanceOf(address)") + addr_word(TREASURY), block),
        "mw": try_call(AM_VAULT, sel("maxWithdraw(address)") + addr_word(TREASURY), block),
        "treasury_stETH_float": try_call(STETH, sel("balanceOf(address)") + addr_word(TREASURY), block),
    }
    if isinstance(s["treasury_vault_shares"], int):
        s["convertToAssets"] = try_call(AM_VAULT, sel("convertToAssets(uint256)") + f"{s['treasury_vault_shares']:064x}", block)
    return s


def main():
    event_block = int(sys.argv[1]) if len(sys.argv) > 1 else 26743087
    ev = find_event(event_block)
    E = ev["block"]
    print(f"# am-rebase-legs rpc={RPC} log_rpc={LOG_RPC}")
    print(f"# event TokenRebased block={E} tx={ev['tx']} report_ts={ev['report_ts']} "
          f"timeElapsed={ev['timeElapsed']}")
    print(f"# pre_shares={ev['pre_shares']} pre_pooled={ev['pre_pooled']}")
    print(f"# post_shares={ev['post_shares']} post_pooled={ev['post_pooled']}")
    print(f"# sharesMintedAsFees={ev['sharesMintedAsFees']}")

    pre = legs(E - 1)
    post = legs(E)
    for tag, s in (("E-1", pre), ("E", post)):
        print(f"\n[{tag}] block {E - 1 if tag == 'E-1' else E}")
        for k, v in s.items():
            print(f"    {k:24s} {v}")

    # exact relative step of the rebase
    # absolute rate delta, and the RELATIVE step (what a balance actually moves by)
    rate_pre = Fraction(ev["pre_pooled"], ev["pre_shares"])
    rate_post = Fraction(ev["post_pooled"], ev["post_shares"])
    d_abs = rate_post - rate_pre
    rel = d_abs / rate_pre
    print(f"\nrate_pre  = {float(rate_pre):.18f}")
    print(f"rate_post = {float(rate_post):.18f}")
    print(f"rate delta (absolute) = {float(d_abs):.12e}")
    print(f"rel_step (relative)   = {float(rel):.12e}   <= a raw stETH balance steps by this")

    def step(k):
        a, b = pre.get(k), post.get(k)
        if isinstance(a, int) and isinstance(b, int):
            return b - a
        return None

    for k in ("stETH_raw", "wstETH_shares", "wstETH_stEthPerToken", "vault_totalAssets",
              "vault_totalSupply", "treasury_vault_shares", "mw", "treasury_stETH_float",
              "convertToAssets"):
        d = step(k)
        if d is None:
            print(f"  step {k:24s} UNMEASURED")
        elif k in ("wstETH_stEthPerToken", "vault_totalAssets", "mw", "treasury_stETH_float",
                   "convertToAssets", "stETH_raw"):
            print(f"  step {k:24s} {d}   ({float(Fraction(d, max(1, pre[k]))):.12e} rel)" if isinstance(pre.get(k), int) and pre[k] else
                  f"  step {k:24s} {d}")
        else:
            print(f"  step {k:24s} {d}")

    d_mw = step("mw")
    if d_mw is None or rel == 0:
        print("\nVERDICT: UNMEASURED (no mw step or no rebase)")
        return
    B_implied = Fraction(d_mw, 1) / rel
    print(f"\nB_implied(mw step) = {int(B_implied)} wei = {float(B_implied) / 1e18:.18f} stETH")
    raw = pre.get("stETH_raw")
    print(f"stETH_raw measured  = {raw} wei")
    if isinstance(raw, int):
        if raw == 0:
            print("P1: RAW LEG IS ZERO => the mw step is NOT the vault's own raw stETH; M-437b REVISED")
        else:
            resid = int(B_implied) - raw
            print(f"P1: residual (B_implied - stETH_raw) = {resid} wei "
                  f"({float(Fraction(resid, raw)):.3e} of the leg)")
            print("P1: " + ("CONFIRMED (raw stETH leg explains the mw step)"
                            if abs(Fraction(resid, raw)) < Fraction(1, 1000)
                            else "REVISED (the raw stETH leg does not explain the mw step)"))
    wsh = step("wstETH_shares")
    print("P2: " + ("CONFIRMED (no wstETH transfer)" if wsh == 0 else f"REVISED (wstETH shares moved {wsh})"))
    ta = step("vault_totalAssets")
    if ta is not None and isinstance(pre.get("wstETH_shares"), int):
        # what a full stEthPerToken reprice of the wstETH leg would add
        full = Fraction(pre["wstETH_stEthPerToken"] if isinstance(pre["wstETH_stEthPerToken"], int) else 0) * pre["wstETH_shares"]
        print(f"P3: wstETH leg marked at stEthPerToken would be ~{int(full / 10**18)} wei stETH and would step "
              f"~{int(Fraction(full, 10**18) * rel)} wei; totalAssets stepped {ta}")


if __name__ == "__main__":
    main()
