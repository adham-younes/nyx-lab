#!/usr/bin/env python3
"""Decide whether a stETH balance step is a REBASE or a FLOW (M-207 method).

  RPC=https://gateway.tenderly.co/public/mainnet \
    python3 rebase-vs-flow.py 26719752 26725120 [head]

For each pin it reads, on the stETH token:
    getTotalShares(), getTotalPooledEther(), totalSupply(),
    balanceOf(treasury), sharesOf(treasury), getPooledEthByShares(1e18)
and, for the span between the first pin and the last, an eth_getLogs census of
Transfer events where the treasury is `from` or `to` (1500-block batches).

Verdict rule
  shares constant  AND  balance == shares * rate at both pins  AND  0 transfers
  => the balance step is a rebase; it is NOT user flow and must not be read as one.
  Any of the three failing means a flow (or a broken model) and needs a manual look.

Read-only: eth_call / eth_getLogs / eth_blockNumber only. No fork, no tx, no gate.
"""
import json
import sys
import time
import urllib.error
import urllib.request
from decimal import Decimal as D, getcontext

from Crypto.Hash import keccak

getcontext().prec = 60
RPC = "https://gateway.tenderly.co/public/mainnet"
STETH = "0xae7ab96520DE3A18E5e111B5EaAb095312D7fE84"
TREAS_ETH = "0x63395EDAF74a80aa1155dB7Cd9BBA976a88DeE4E"   # AmmTreasuryEth (in-scope)
TRANSFER = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
BATCH = 1500


def sel(sig):
    k = keccak.new(digest_bits=256)
    k.update(sig.encode())
    return "0x" + k.hexdigest()[:8]


def rpc(method, params, retries=6):
    body = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}
    last = None
    for i in range(retries):
        time.sleep(0.35)
        req = urllib.request.Request(
            RPC, json.dumps(body).encode(), {"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=40) as r:
                out = json.loads(r.read())
        except urllib.error.HTTPError as e:         # 429 / 403 -> back off and retry
            last = {"transport_error": str(e)}
            time.sleep(1.5 * (i + 1))
            continue
        except Exception as e:
            last = {"transport_error": str(e)}
            continue
        if "error" in out:                          # EVM or node error, do not retry blindly
            return out
        return out
    return last or {"transport_error": "unknown"}


def call(to, data, blk):
    out = rpc("eth_call", [{"to": to, "data": data}, blk])
    if "result" not in out:
        return None, out
    return int(out["result"], 16) if out["result"] not in ("0x", "") else 0, out


def head():
    out = rpc("eth_blockNumber", [])
    return int(out["result"], 16)


def snapshot(blk_tag, label):
    s = {}
    for name, sig in [("total_shares", "getTotalShares()"),
                      ("total_pooled", "getTotalPooledEther()"),
                      ("total_supply", "totalSupply()"),
                      ("rate_1e18", "getPooledEthByShares(uint256)")]:
        data = sel(sig)
        if name == "rate_1e18":
            data += format(10 ** 18, "064x")            # arg = 1e18
        v, raw = call(STETH, data, blk_tag)
        s[name] = v if v is not None else raw
    for name, sig, arg in [("bal_treas", "balanceOf(address)", TREAS_ETH),
                           ("shares_treas", "sharesOf(address)", TREAS_ETH)]:
        data = sel(sig) + "0" * 24 + arg[2:].lower()
        v, raw = call(STETH, data, blk_tag)
        s[name] = v if v is not None else raw
    print(f"[{label}] block {blk_tag}")
    for k, v in s.items():
        print(f"   {k:14s} {v}")
    return s


def transfers(from_blk, to_blk, topic_idx, addr_topic):
    """topic_idx 1 => addr is `from`; 2 => addr is `to`."""
    topics = [TRANSFER, None, None]
    topics[topic_idx] = addr_topic
    out = []
    b = from_blk
    batches = 0
    while b <= to_blk:
        hi = min(b + BATCH - 1, to_blk)
        r = rpc("eth_getLogs", [{"address": STETH,
                                 "fromBlock": hex(b), "toBlock": hex(hi),
                                 "topics": topics}])
        batches += 1
        if "result" not in r:
            print(f"   LOGS FAIL [{hex(b)},{hex(hi)}] {str(r)[:200]}")
            return None, batches
        out.extend(r["result"])
        b = hi + 1
    return out, batches


def main():
    pins = [int(x) for x in sys.argv[1:]] or [26719752, 26725120]
    h = head()
    print(f"RPC {RPC}\nhead {h} ({hex(h)})")
    snaps = []
    for i, p in enumerate(pins):
        snaps.append(snapshot(hex(p), f"pin{i}"))
    snaps.append(snapshot("latest", "head"))

    print("\n--- rate / implied balance (balance == shares * rate must hold exactly) ---")
    for i, s in enumerate(snaps):
        if not all(isinstance(s[k], int) for k in ("rate_1e18", "shares_treas", "bal_treas")):
            print(f" pin{i}: INCOMPLETE {s}")
            continue
        rate = D(s["rate_1e18"]) / D(10 ** 18)
        implied = D(s["shares_treas"]) * rate
        bal = D(s["bal_treas"])
        print(f" pin{i}: rate={rate:.18f} shares={s['shares_treas']} "
              f"bal={bal/10**18:.18f} implied={implied/10**18:.18f} "
              f"diff_wei={bal - implied:.6f}")

    print("\n--- step between consecutive pins ---")
    keys = ("bal_treas", "shares_treas", "rate_1e18")
    for i in range(1, len(snaps)):
        a, b = snaps[i - 1], snaps[i]
        if not all(isinstance(x[k], int) for x in (a, b) for k in keys):
            print(f" step {i-1}->{i}: INCOMPLETE")
            continue
        d_bal = D(b["bal_treas"]) - D(a["bal_treas"])
        d_sh = b["shares_treas"] - a["shares_treas"]
        r_a = D(a["rate_1e18"]) / D(10 ** 18)
        r_b = D(b["rate_1e18"]) / D(10 ** 18)
        rebase_only = D(a["shares_treas"]) * (r_b - r_a)
        print(f" step {i-1}->{i}: d_balance_wei={d_bal:.6f} d_shares={d_sh} "
              f"rate {r_a:.18f} -> {r_b:.18f} (drift {r_b-r_a:.3E})")
        print(f"   rebase_explains_wei={rebase_only:.6f} residual_wei={d_bal - rebase_only:.6f}")

    print("\n--- Transfer census: stETH, treasury as from / as to ---")
    lo, hi = pins[0], (pins[-1] if len(pins) > 1 else h)
    tot = 0
    ok = True
    for idx, label in [(1, "from_treasury"), (2, "to_treasury")]:
        addr_topic = "0x" + "0" * 24 + TREAS_ETH[2:].lower()
        logs, batches = transfers(lo, hi, idx, addr_topic)
        if logs is None:
            ok = False
            print(f" {label}: CENSUS INCOMPLETE ({batches} batches)")
            continue
        tot += len(logs)
        print(f" {label}: {len(logs)} transfers over [{lo},{hi}] in {batches} batches")
        for lg in logs[:10]:
            print("   ", lg["transactionHash"], lg["blockNumber"],
                  lg["topics"][1][-40:], "->", lg["topics"][2][-40:], int(lg["data"], 16))
    print(f" total treasury transfers in span: {tot}" + ("" if ok else " (INCOMPLETE)"))


if __name__ == "__main__":
    main()
