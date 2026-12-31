#!/usr/bin/env python3
"""Locate every Lido stETH rebase inside a block span and test whether a vault
stETH balance step is REBASE-explained, share-exactly (extends M-207 / M-380).

  RPC=https://rpc.mevblocker.io CHUNK=9000 python3 steth-rebase-locate.py 26730000 26746657

LOG_RPC (getLogs endpoint, default = RPC) and CHUNK (blocks per getLogs call) are env-overridable:
drpc caps free-plan getLogs at 100 blocks (rule 82); mevblocker serves 9,000-block windows and
archive eth_call. Requests carry a curl UA (bot UA filters are common on public endpoints).

Reads, per pin: stETH getTotalShares / getTotalPooledEther / getPooledEthByShares(1e18),
balanceOf(vault) and sharesOf(vault).  Then an eth_getLogs census of TokenRebased
on the stETH token over the span (CHUNK-block batches, see above).

Verdict rule
  balance == shares * rate (wei-exact) at every pin  AND  a TokenRebased exists  AND
  d_balance == shares_held_at_rebase * (rate_after - rate_before)  =>  REBASE_EXPLAINED.
  If the span shows a balance step with NO TokenRebased, the step is a FLOW or a broken
  model and must be chased (that is the falsifier this harness exists for).

Read-only: eth_call / eth_getLogs / eth_blockNumber only. No fork, no tx, no gate.
"""
import json
import os
import sys
import time
import urllib.error
import urllib.request

from Crypto.Hash import keccak

RPC = os.environ.get("RPC", "https://eth.drpc.org")
LOG_RPC = os.environ.get("LOG_RPC", RPC)   # getLogs-capable archive endpoint (rule 82)
STETH = "0xae7ab96520DE3A18E5e111B5EaAb095312D7fE84"
VAULT = "0xb8a451107a9f87fde481d4d686247d6e43ed715e"
WAD = 10 ** 18
CHUNK = int(os.environ.get("CHUNK", "100"))
REBASED = ("TokenRebased(uint256,uint256,uint256,uint256,uint256,uint256,uint256)")


def sel(sig):
    k = keccak.new(digest_bits=256)
    k.update(sig.encode())
    return "0x" + k.hexdigest()[:8]


def topic(sig):
    k = keccak.new(digest_bits=256)
    k.update(sig.encode())
    return "0x" + k.hexdigest()


def rpc(method, params, retries=6, url=None):
    body = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}
    for i in range(retries):
        req = urllib.request.Request(
            url or RPC, json.dumps(body).encode(),
            {"content-type": "application/json", "user-agent": "curl/8.5.0"})
        try:
            with urllib.request.urlopen(req, timeout=40) as r:
                out = json.loads(r.read())
        except urllib.error.HTTPError:
            time.sleep(1.2 * (i + 1))
            continue
        except Exception:
            time.sleep(0.8 * (i + 1))
            continue
        if "error" in out:
            return out
        return out
    return {"transport_error": "retries exhausted"}


def call(to, data, blk):
    out = rpc("eth_call", [{"to": to, "data": data}, hex(blk)])
    if "result" not in out:
        return None, out.get("error")
    res = out["result"]
    return (int(res, 16) if res not in ("0x", "") else 0), None


def addr_word(a):
    return "0" * 24 + a[2:].lower()


def snapshot(blk, label):
    s = {"block": blk, "label": label}
    for name, sig, arg in [
        ("total_shares", "getTotalShares()", ""),
        ("total_pooled", "getTotalPooledEther()", ""),
        ("rate_1e18", "getPooledEthByShares(uint256)", format(WAD, "064x")),
        ("bal_vault", "balanceOf(address)", addr_word(VAULT)),
        ("shares_vault", "sharesOf(address)", addr_word(VAULT)),
    ]:
        v, err = call(STETH, sel(sig) + arg, blk)
        s[name] = v if v is not None else f"ERR {err}"
    ok = all(isinstance(s[k], int) for k in ("rate_1e18", "bal_vault", "shares_vault"))
    if ok:
        implied = s["shares_vault"] * s["rate_1e18"] // WAD
        s["implied"] = implied
        s["diff_wei"] = s["bal_vault"] - implied
    print(f"[{label}] {blk}  rate={s['rate_1e18']}  shares_vault={s['shares_vault']}  "
          f"bal_vault={s['bal_vault']}  bal-shares*rate={s.get('diff_wei')}  "
          f"total_shares={s['total_shares']}  total_pooled={s['total_pooled']}")
    return s


def rebase_census(lo, hi):
    t = topic(REBASED)
    out, b = [], lo
    while b <= hi:
        c = min(b + CHUNK - 1, hi)
        r = rpc("eth_getLogs", [{"address": STETH, "fromBlock": hex(b),
                                 "toBlock": hex(c), "topics": [t]}], url=LOG_RPC)
        if "result" not in r:
            print(f"   LOGS FAIL [{b},{c}] {str(r)[:180]}")
            return None
        out.extend(r["result"])
        b = c + 1
    return out


def main():
    spans = [int(x) for x in sys.argv[1:]]
    lo, hi = (spans[0], spans[1]) if len(spans) >= 2 else (26741102, 26746657)
    h = rpc("eth_blockNumber", [])
    head = int(h["result"], 16) if "result" in h else None
    print(f"# steth-rebase-locate rpc={RPC} log_rpc={LOG_RPC} chunk={CHUNK} head={head} "
          f"span=[{lo},{hi}] vault={VAULT}", flush=True)

    pins = [lo, 26744300, 26744310, 26744470, hi]
    pins = sorted({p for p in pins if lo <= p <= hi})
    snaps = [snapshot(p, f"pin{i}") for i, p in enumerate(pins)]

    print("\n--- TokenRebased census on stETH ---")
    logs = rebase_census(lo, hi)
    if logs is None:
        print("CENSUS INCOMPLETE")
        return 1
    print(f"events={len(logs)} in [{lo},{hi}]")
    for lg in logs:
        d = lg["data"][2:]
        words = [int(d[i:i + 64], 16) for i in range(0, len(d), 64)]
        print(f"   block={int(lg['blockNumber'],16)} ts_topic={int(lg['topics'][1],16)} "
              f"tx={lg['transactionHash']} data_words={words}")

    print("\n--- step table (OBSERVED) ---")
    for a, b in zip(snaps, snaps[1:]):
        if not all(isinstance(x.get(k), int) for x in (a, b)
                   for k in ("rate_1e18", "bal_vault", "shares_vault")):
            print(f" {a['block']}->{b['block']}: INCOMPLETE")
            continue
        d_bal = b["bal_vault"] - a["bal_vault"]
        d_sh = b["shares_vault"] - a["shares_vault"]
        r_a = a["rate_1e18"]
        r_b = b["rate_1e18"]
        rebase_only = a["shares_vault"] * (r_b - r_a) // WAD
        print(f" {a['block']}->{b['block']}: d_bal={d_bal} d_shares={d_sh} "
              f"rebase_explains={rebase_only} residual={d_bal - rebase_only}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
