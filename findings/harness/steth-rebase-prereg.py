#!/usr/bin/env python3
"""Pre-registered falsifier for S117/M-417: `idle = shares x rate` on the stETH AM vault.

M-417 predicted that the next Lido `TokenRebased` (period 7,146 blocks / 86,400 s, last seen
26,743,087 => due ~26,750,233) raises the vault's stETH balance by shares_held * d_rate and
that a bit-identical balance at the due block with no vault transfer FALSIFIES the model
(an unnamed fourth writer). That prediction lived only in prose, so it could be re-fitted
after the fact. This harness freezes it: `record` pins the pre-state into JSON (with the block
hash), `check` evaluates the later pin against it and refuses to accept a fitted answer.

  python3 steth-rebase-prereg.py record 26746657        # freeze the pre-state (once)
  python3 steth-rebase-prereg.py check                  # evaluate at head-1
  python3 steth-rebase-prereg.py check 26750240         # evaluate at an explicit pin

Verdicts (check)
  FLAT_CONSISTENT      no TokenRebased in (pre_pin, pin] and idle unchanged -> still inside
                       the pre-registered epoch; not yet a test, run again later.
  CONFIRMED            a TokenRebased exists, vault shares unchanged across it, and
                       idle_pin - idle_pre == floor(s*pooled_after//shares_after)
                                          - floor(s*pooled_before//shares_before)  (wei-exact).
  FALSIFIED            a TokenRebased exists, no vault transfer, and idle did not step.
  FLOW_OR_BROKEN       shares changed or the step != the model step -> chase, do not explain.

Read-only: eth_call / eth_getLogs / eth_blockNumber / eth_getBlockByNumber. No tx, no fork, no gate.
drpc caps getLogs at 100 blocks (rule 82) -> LOG_RPC defaults to mevblocker, CHUNK to 9,000.
"""
import importlib.util
import json
import os
import sys
import time
import urllib.error
import urllib.request

from Crypto.Hash import keccak

_here = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("navprobe", os.path.join(_here, "pools-am-nav-probe.py"))
nav = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(nav)
call, as_int, addr_word = nav.call, nav.as_int, nav.addr_word

RPC = os.environ.get("RPC", "https://eth.drpc.org")
LOG_RPC = os.environ.get("LOG_RPC", "https://rpc.mevblocker.io")
CHUNK = int(os.environ.get("CHUNK", "9000"))
nav.RPC = RPC

STETH = "0xae7ab96520DE3A18E5e111B5EaAb095312D7fE84"
AM_VAULT = "0xb8a451107a9f87fde481d4d686247d6e43ed715e"
WITHDRAW_MANAGER = "0xad88f84c152f9a65f71472235f9e8f3f63abee79"
PREREG = os.environ.get("PREREG_FILE", os.path.join(_here, "steth-rebase-prereg.json"))
REBASE_PERIOD = 7146          # M-417, measured 26,735,941 -> 26,743,087
# S121/M-430: the block interval is a random variable (timeElapsed == 86,400 s in 29/29 events,
# block interval 7,141..7,190 over 29 intervals) -> the due block is a WINDOW, not a point.
DUE_WINDOW = (26750228, 26750277)   # 26,743,087 + [7,141, 7,190]
APR_BAND = (2.0, 3.5)         # S117 §2 pre-registered band


def sel(sig):
    k = keccak.new(digest_bits=256)
    k.update(sig.encode())
    return "0x" + k.hexdigest()[:8]


def topic(sig):
    k = keccak.new(digest_bits=256)
    k.update(sig.encode())
    return "0x" + k.hexdigest()


def rpc(method, params, url=None, retries=5):
    body = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}
    for i in range(retries):
        req = urllib.request.Request(url or RPC, json.dumps(body).encode(),
                                     {"content-type": "application/json",
                                      "user-agent": "curl/8.5.0"})
        try:
            with urllib.request.urlopen(req, timeout=45) as r:
                out = json.loads(r.read())
        except Exception:
            time.sleep(1.0 * (i + 1))
            continue
        if "error" in out:
            return out
        return out
    return {"transport_error": "retries exhausted"}


def head():
    out = rpc("eth_blockNumber", [])
    return int(out["result"], 16)


def block_hash(blk):
    out = rpc("eth_getBlockByNumber", [hex(blk), False])
    return (out.get("result") or {}).get("hash")


def state(blk):
    s = {}
    s["total_shares"] = as_int(call(STETH, sel("getTotalShares()"), blk))
    s["total_pooled"] = as_int(call(STETH, sel("getTotalPooledEther()"), blk))
    s["vault_shares"] = as_int(call(STETH, sel("sharesOf(address)") + addr_word(AM_VAULT), blk))
    s["vault_idle"] = as_int(call(STETH, sel("balanceOf(address)") + addr_word(AM_VAULT), blk))
    s["fee"] = as_int(call(WITHDRAW_MANAGER, sel("getWithdrawFee()"), blk))
    s["model_idle"] = s["vault_shares"] * s["total_pooled"] // s["total_shares"]
    s["identity_residual"] = s["vault_idle"] - s["model_idle"]
    return s


def rebase_census(lo, hi):
    """All TokenRebased on stETH in [lo, hi] (inclusive), oldest first."""
    t0 = topic("TokenRebased(uint256,uint256,uint256,uint256,uint256,uint256,uint256)")
    found, b = [], lo
    while b <= hi:
        top = min(b + CHUNK - 1, hi)
        out = rpc("eth_getLogs", [{"address": STETH, "topics": [t0],
                                   "fromBlock": hex(b), "toBlock": hex(top)}], url=LOG_RPC)
        if "result" not in out:
            sys.stderr.write(f"  getLogs {b}-{top} failed: {out.get('error') or out}\n")
            b = top + 1
            continue
        for lg in out["result"]:
            w = [int(x, 16) for x in _words(lg["data"])]
            found.append({"block": int(lg["blockNumber"], 16), "tx": lg["transactionHash"],
                          "timeElapsed": w[0], "pre_shares": w[1], "pre_pooled": w[2],
                          "post_shares": w[3], "post_pooled": w[4]})
        b = top + 1
    return sorted(found, key=lambda e: (e["block"], e["tx"]))


def _words(data):
    h = data[2:]
    return [h[i:i + 64] for i in range(0, len(h), 64)]


def cmd_record(blk):
    if os.path.exists(PREREG):
        sys.stderr.write(f"prereg already frozen at {PREREG}; delete it to re-record\n")
        return 2
    s = state(blk)
    if s["identity_residual"] != 0:
        print(f"# WARNING identity residual {s['identity_residual']} != 0 at prereg pin")
    prior = rebase_census(max(0, blk - 4 * REBASE_PERIOD), blk)
    last = prior[-1]["block"] if prior else None
    rec = {"pre_pin": blk, "pre_block_hash": block_hash(blk), "recorded_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "steth": STETH, "am_vault": AM_VAULT, "pre": s, "last_rebase_block": last,
           "rebase_period_blocks": REBASE_PERIOD, "apr_band_pct": APR_BAND,
           "due_block": (last + REBASE_PERIOD) if last else None,
           "prediction": "idle steps by floor(s*pooled_after//shares_after) - floor(s*pooled_before//shares_before);"
                         " a flat idle at the due block with no vault transfer FALSIFIES idle=shares*rate",
           "rate": s["total_pooled"] / s["total_shares"]}
    with open(PREREG, "w") as f:
        json.dump(rec, f, indent=1, sort_keys=True)
    print(f"# FROZEN {PREREG}")
    print(f"pre_pin={blk} hash={rec['pre_block_hash']}")
    print(f"shares={s['vault_shares']} idle={s['vault_idle']} fee={s['fee']} rate={rec['rate']:.18f}")
    print(f"last_rebase={last} due~={rec['due_block']}")
    return 0


def cmd_check(blk=None):
    if not os.path.exists(PREREG):
        sys.stderr.write("no prereg file; run `record <pin>` first\n")
        return 2
    with open(PREREG) as f:
        rec = json.load(f)
    pre = rec["pre"]
    pin = head() - 1 if blk is None else blk
    if pin <= rec["pre_pin"]:
        sys.stderr.write(f"pin {pin} <= pre_pin {rec['pre_pin']}\n")
        return 2
    s = state(pin)
    ev = rebase_census(rec["pre_pin"] + 1, pin)
    rate_now = s["total_pooled"] / s["total_shares"]
    rate_pre = pre["total_pooled"] / pre["total_shares"]
    print(f"# prereg pin {rec['pre_pin']} ({rec['pre_block_hash']})  check pin {pin}")
    print(f"  shares  pre {pre['vault_shares']}  now {s['vault_shares']}  "
          f"{'SAME' if pre['vault_shares'] == s['vault_shares'] else 'CHANGED'}")
    print(f"  idle    pre {pre['vault_idle']}  now {s['vault_idle']}  "
          f"delta {s['vault_idle'] - pre['vault_idle']:+d}")
    print(f"  rate    pre {rate_pre:.18f}  now {rate_now:.18f}  "
          f"delta {rate_now - rate_pre:+.18e} ({(rate_now / rate_pre - 1) * 100:+.9f}%)")
    print(f"  identity residual now {s['identity_residual']} (0 = balance == shares*pooled//shares)")
    print(f"  fee     pre {pre['fee']}  now {s['fee']}  "
          f"{'SAME' if pre['fee'] == s['fee'] else 'CHANGED (ceiling moved - re-bisect)'}")
    x_pre = -(-pre["vault_idle"] * 10 ** 18 // (10 ** 18 - pre["fee"])) if pre["fee"] < 10 ** 18 else None
    x_now = -(-s["vault_idle"] * 10 ** 18 // (10 ** 18 - s["fee"])) if s["fee"] < 10 ** 18 else None
    d = (x_now - x_pre) if (x_pre is not None and x_now is not None) else "n/a"
    print(f"  X_obs   model pre {x_pre}  now {x_now}  delta {d}")
    print(f"  TokenRebased in ({rec['pre_pin']}, {pin}]: {len(ev)}")
    for e in ev:
        r0, r1 = e["pre_pooled"] / e["pre_shares"], e["post_pooled"] / e["post_shares"]
        apr = (r1 / r0 - 1) * 365 * 100
        print(f"    block {e['block']} tx {e['tx'][:18]}… timeElapsed {e['timeElapsed']} "
              f"rate {r0:.18f} -> {r1:.18f} ({(r1 / r0 - 1) * 100:+.9f}%, {apr:.4f}%/yr)")
        if rec["apr_band_pct"][0] <= apr <= rec["apr_band_pct"][1]:
            print(f"      APR {apr:.4f}% INSIDE the pre-registered band {rec['apr_band_pct']}")
        else:
            print(f"      APR {apr:.4f}% OUTSIDE the pre-registered band {rec['apr_band_pct']} -> record, do not fit")

    shares_same = pre["vault_shares"] == s["vault_shares"]
    idle_delta = s["vault_idle"] - pre["vault_idle"]
    if not ev:
        if idle_delta == 0:
            due = rec.get("due_block") or (rec["last_rebase_block"] + REBASE_PERIOD)
            print(f"\nVERDICT FLAT_CONSISTENT - no rebase in window, idle unchanged; due block ~{due} "
                  f"(head {pin}, {due - pin if due else '?'} blocks away). Re-run at the due block.\n"
                  f"  due block {due} is the MODE; the measured due WINDOW is "
                  f"[{DUE_WINDOW[0]}, {DUE_WINDOW[1]}] (S121/M-430: 29 intervals, block spread 49), "
                  f"i.e. {DUE_WINDOW[0] - pin if pin else '?'}..{DUE_WINDOW[1] - pin if pin else '?'} "
                  f"blocks from this pin. Flat inside the window with zero TokenRebased is "
                  f"FLAT_CONSISTENT, never 'late'.")
            return 0
        print(f"\nVERDICT FLOW_OR_BROKEN - idle stepped {idle_delta:+d} with NO TokenRebased in the "
              f"window -> a transfer or an unnamed writer; chase (rule 95/97).")
        return 1
    first = ev[0]
    exp_after = pre["vault_shares"] * first["post_pooled"] // first["post_shares"]
    exp_before = pre["vault_shares"] * first["pre_pooled"] // first["pre_shares"]
    exp_step = exp_after - exp_before
    print(f"\n  model step at block {first['block']} on the FROZEN share count "
          f"{pre['vault_shares']}:\n    {exp_before} -> {exp_after} = {exp_step:+d}")
    if not shares_same:
        print(f"\nVERDICT FLOW_OR_BROKEN - vault shares changed "
              f"({pre['vault_shares']} -> {s['vault_shares']}); flows and the rebase are mixed, "
              f"date the transfers before claiming the step.")
        return 1
    if idle_delta == 0:
        print(f"\nVERDICT FALSIFIED - a TokenRebased exists at {first['block']} and the vault shares are "
              f"unchanged, yet idle is bit-identical ({idle_delta:+d}). `idle = shares*rate` is broken: "
              f"an unnamed fourth writer exists. Chase it, do not explain it.")
        return 1
    if idle_delta == exp_step:
        print(f"\nVERDICT CONFIRMED - idle stepped {idle_delta:+d} == the model step to the wei "
              f"(residual 0). idle = shares*rate holds across a block-dated rebase.")
        if x_pre is not None and x_now is not None:
            print(f"  X_obs moved {x_now - x_pre:+d} (fee {'unchanged' if s['fee'] == pre['fee'] else 'CHANGED'})")
        return 0
    print(f"\nVERDICT FLOW_OR_BROKEN - idle stepped {idle_delta:+d} but the model step is {exp_step:+d} "
          f"(difference {idle_delta - exp_step:+d}); a transfer is inside the window or the model is wrong.")
    return 1


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in ("record", "check"):
        print(__doc__)
        sys.exit(2)
    if sys.argv[1] == "record":
        if len(sys.argv) < 3:
            sys.exit("record needs a pin")
        sys.exit(cmd_record(int(sys.argv[2])))
    sys.exit(cmd_check(int(sys.argv[2]) if len(sys.argv) > 2 else None))
