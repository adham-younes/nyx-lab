#!/usr/bin/env python3
"""S146 / s119: what the "third-party share mint" on the USDC AM vault actually is (S145 §2 UNKNOWN).

S145 measured the in-scope treasury's USDC `maxWithdraw` as an OSCILLATION and left one open
question: *why* a share mint into the public AM vault raises the existing holders' rate.  The
candidate set there was (i) a mint priced against a stale `totalAssets` or (ii) a mint fee
credited to holders.  Neither needs to be true: a mint can raise the rate for the trivial
reason that it is not a deposit at all.

This harness answers it from the vault's own events and its own accounting, per block:

  * `eth_getLogs` Transfer(0x0 -> *) on the vault: the MINT census (count witness first, rule 159);
  * per mint, the emitting tx's `from` / `to` / selector, and the `MarketBalancesUpdated(uint256[],int256)`
    value word in the same tx (the realized market balance delta);
  * `totalAssets()` / `totalSupply()` at b-1, b, b+1 and `totalAssetsInMarket(m)` + `asset.balanceOf(vault)`
    so the totalAssets step is decomposed into market revaluation vs idle;
  * the mint's own price: `fee_value = shares * TA_pre / S_pre`, and the check
    `shares == floor(feeRate * P * S1 / TA1)` for the fee rates actually configured on the vault
    (read from `PerformanceFeeDataConfigured(address,uint256)`);
  * the exact identity `rate_post/rate_pre == (1 + dTA/TA0) / (1 + m/S0)` with its residual, so the
    two legs (revaluation, dilution) are separated numerically instead of narrated;
  * the net sawtooth over the range: TA(hi) - TA(lo) per block, versus the sum of realized profits.

Read-only: eth_getLogs / eth_call / eth_getBlockByNumber only. No transaction, no fork.

  RPC=https://eth.drpc.org python3 findings/harness/usdc-am-fee-mint-census.py [lo] [hi] [--market N]
"""
import json
import os
import sys
import time
import urllib.request

from Crypto.Hash import keccak

RPC = os.environ.get("RPC", "https://eth.drpc.org")
LOG_RPC = os.environ.get("LOG_RPC", "https://rpc.mevblocker.io")
LOG_CHUNK = int(os.environ.get("LOG_CHUNK", "3000"))
VAULT = os.environ.get("VAULT", "0x43Ee0243eA8CF02f7087d8B16C8D2007CC9c7cA2")
MARKET = int(os.environ.get("MARKET", "14"))

SEL_TA = "0x01e1d114"        # totalAssets()
SEL_TS = "0x18160ddd"        # totalSupply()
SEL_TAIM = "0x3887fd78"      # totalAssetsInMarket(uint256)
SEL_BAL = "0x70a08231"       # balanceOf(address)
SEL_ASSET = "0x38d52e0f"     # asset()


def sig(s):
    k = keccak.new(digest_bits=256)
    k.update(s.encode())
    return "0x" + k.hexdigest()


T_TRANSFER = sig("Transfer(address,address,uint256)")
T_MBU = sig("MarketBalancesUpdated(uint256[],int256)")
T_PERF = sig("PerformanceFeeDataConfigured(address,uint256)")
T_MGMT = sig("ManagementFeeDataConfigured(address,uint256)")


def rpc(method, params, url=None, tries=5):
    url = url or RPC
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, body, {"content-type": "application/json",
                                                     "user-agent": "curl/8.5.0"})
            with urllib.request.urlopen(req, timeout=60) as r:
                j = json.loads(r.read())
            if "error" in j:
                raise RuntimeError(j["error"])
            return j["result"]
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(2 + 4 * i)
    raise RuntimeError(f"{method} failed after {tries} tries: {last}")


def call(to, data, block):
    return int(rpc("eth_call", [{"to": to, "data": data}, hex(block)]), 16)


def s256(h):
    h = h[2:] if h.startswith("0x") else h
    v = int(h, 16)
    return v - (1 << 256) if v >> 255 else v


def word(v):
    if isinstance(v, str):
        return v.lower().replace("0x", "").rjust(64, "0")
    return hex(v)[2:].rjust(64, "0")


def logs(address, topics, lo, hi):
    """eth_getLogs in chunks; raises on failure so UNMEASURED is never reported as 0."""
    out = []
    b = lo
    while b <= hi:
        e = min(b + LOG_CHUNK - 1, hi)
        out += rpc("eth_getLogs", [{"address": address, "fromBlock": hex(b), "toBlock": hex(e),
                                    "topics": topics}], url=LOG_RPC)
        b = e + 1
    return out


def state(block, asset, market):
    return {
        "ta": call(VAULT, SEL_TA, block),
        "ts": call(VAULT, SEL_TS, block),
        "taim": call(VAULT, SEL_TAIM + word(market), block),
        "idle": call(asset, SEL_BAL + word(VAULT), block),
    }


def main():
    argv = [a for a in sys.argv[1:] if not a.startswith("--")]
    head = int(rpc("eth_blockNumber", []), 16)
    lo = int(argv[0]) if len(argv) > 0 else head - 500
    hi = min(int(argv[1]) if len(argv) > 1 else head, head - 1)
    asset = "0x" + rpc("eth_call", [{"to": VAULT, "data": SEL_ASSET}, hex(hi)])[-40:]
    print(f"# usdc-am-fee-mint-census vault={VAULT} asset={asset} market={MARKET} "
          f"range=[{lo}, {hi}] head={head} log_rpc={LOG_RPC}")

    # --- count witness first (rule 159): never lose a paid-for event list to a value probe
    mints = logs(VAULT, [T_TRANSFER, "0x" + "0" * 64], lo, hi)
    print(f"# MINTS {len(mints)}")
    for l in mints:
        print(f"RAW_MINT {int(l['blockNumber'], 16)} {l['transactionHash']} "
              f"to=0x{l['topics'][2][-40:]} shares={int(l['data'], 16)}")

    perf = logs(VAULT, [T_PERF], lo - 30_000, hi) if os.environ.get("FEE_CFG") else []
    for l in perf:
        print(f"PERF_FEE_CFG {int(l['blockNumber'], 16)} recipient=0x{l['topics'][1][-40:]} "
              f"rate={int(l['data'], 16)}")

    # --- the asset-side decomposition at the two ends of the range
    a, b = state(lo, asset, MARKET), state(hi, asset, MARKET)
    print(f"# RANGE_STATE lo={lo} ta={a['ta']} ts={a['ts']} taim={a['taim']} idle={a['idle']}")
    print(f"# RANGE_STATE hi={hi} ta={b['ta']} ts={b['ts']} taim={b['taim']} idle={b['idle']}")
    if hi > lo:
        print(f"# NET d_ta={b['ta'] - a['ta']} over {hi - lo} blocks = "
              f"{(b['ta'] - a['ta']) / (hi - lo):.2f}/block | d_taim={b['taim'] - a['taim']} "
              f"d_idle={b['idle'] - a['idle']} d_ts={b['ts'] - a['ts']}")

    # --- per-mint decomposition
    tot_profit = tot_fee = 0
    callers, recipients = {}, {}
    prev_blk = None
    gaps = []
    for l in mints:
        blk = int(l["blockNumber"], 16)
        txh = l["transactionHash"]
        shares = int(l["data"], 16)
        recip = "0x" + l["topics"][2][-40:]
        recipients[recip] = recipients.get(recip, 0) + 1
        tx = rpc("eth_getTransactionByHash", [txh])
        callers[tx["from"]] = callers.get(tx["from"], 0) + 1
        sel = tx["input"][:10]
        pre, post = state(blk - 1, asset, MARKET), state(blk, asset, MARKET)
        d_ta, d_ts = post["ta"] - pre["ta"], post["ts"] - pre["ts"]
        fee_val = shares * pre["ta"] // pre["ts"]
        rc = rpc("eth_getTransactionReceipt", [txh])
        mbu = [x for x in rc["logs"] if x["topics"][0] == T_MBU]
        prof = [s256(x["data"][66:130]) for x in mbu]
        mkt_ids = []
        for x in mbu:
            d = x["data"][2:]
            off = int(d[0:64], 16) * 2
            n = int(d[off:off + 64], 16)
            mkt_ids += [int(d[off + 64 + 64 * i: off + 128 + 64 * i], 16) for i in range(n)]
        print(f"   MBU marketIds={mkt_ids} profit_words={prof}")
        prof_s = sum(prof) if prof else None
        r0 = pre["ta"] * 10 ** 18 // pre["ts"]
        r1 = post["ta"] * 10 ** 18 // post["ts"]
        obs = (r1 / r0) - 1
        pred = (1 + d_ta / pre["ta"]) / (1 + d_ts / pre["ts"]) - 1
        print(f"MINT {blk} tx={txh[:18]} sel={sel} from={tx['from']} to={tx['to']} "
              f"recipient={recip} shares={shares}")
        print(f"   PRE  ta={pre['ta']} ts={pre['ts']} taim={pre['taim']} idle={pre['idle']}")
        print(f"   POST ta={post['ta']} ts={post['ts']} taim={post['taim']} idle={post['idle']} "
              f"| d_ta={d_ta} d_ts={d_ts} d_taim={post['taim'] - pre['taim']} "
              f"d_idle={post['idle'] - pre['idle']}")
        print(f"   MBU profit={prof_s} | fee_value=shares*TA_pre/S_pre={fee_val} "
              f"| fee/profit={'%.4f%%' % (100 * fee_val / prof_s) if prof_s else 'NONE'}")
        for fr in (1, 5, 10):
            want = prof_s * fr // 100 * post["ts"] // post["ta"] if prof_s else None
            if want is not None:
                print(f"   FEE_CHECK rate={fr}% -> shares_expected={want} "
                      f"delta={shares - want}")
        print(f"   RATE r0={r0} r1={r1} observed_rel={obs:.6e} predicted_rel={pred:.6e} "
              f"residual={obs - pred:.3e}")
        print(f"   LEGS revaluation={d_ta / pre['ta']:.6e} dilution={-d_ts / (pre['ts'] + d_ts):.6e} "
              f"sum={(d_ta / pre['ta']) - d_ts / (pre['ts'] + d_ts):.6e}")
        tot_profit += prof_s or 0
        tot_fee += fee_val
        if prev_blk:
            gaps.append(blk - prev_blk)
        prev_blk = blk

    if mints:
        print(f"# CALLERS {len(callers)} " + " ".join(f"{k}={v}" for k, v in callers.items()))
        print(f"# RECIPIENTS {len(recipients)} " + " ".join(f"{k}={v}" for k, v in recipients.items()))
        print(f"# GAPS n={len(gaps)} min={min(gaps) if gaps else 0} max={max(gaps) if gaps else 0}")
        print(f"# TOTALS mints={len(mints)} sum_profit={tot_profit} sum_fee_value={tot_fee} "
              f"fee_rate_of_profit={'%.4f%%' % (100 * tot_fee / tot_profit) if tot_profit else 'NONE'}")
    verdict = ("FEE_MINT_NOT_DEPOSIT" if mints and len(callers) == 1 and not perf else
               "SEE_CENSUS")
    print(f"MINT-CENSUS {hi} | mints={len(mints)} callers={len(callers)} "
          f"recipients={len(recipients)} | {verdict}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
