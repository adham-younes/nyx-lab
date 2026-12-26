#!/usr/bin/env python3
"""S38: which free RPC (if any) can serve HISTORICAL state and WIDE eth_getLogs?

Closes the standing BLOCKED item M-008 ("event reconstruction needs an archive RPC").

Read-only: eth_blockNumber / eth_call / eth_getLogs / eth_getBlockByNumber. No transaction.

Falsifiable predicates per endpoint:
  P1  eth_call AmmTreasuryEth.getLiquidityPoolBalance() at block 26,705,170 must return
      30,334,758,446,188,595,069 (recorded live at that block in S29 / facts.pin_26705170).
      A node that silently serves the LATEST state returns 30,346,520,421,426,792,777
      (this tick, 26,711,721) -> REJECT as non-historical.
  P2  same call at 26,000,000 and 20,000,000 -> archive depth (value + exact error text).
  P3  eth_getLogs ladder over [latest-span, latest] with the in-scope router as address filter
      and a topic that cannot exist (zero payload): the largest accepted span is the log window.
  control: eth_getBlockByNumber(26,000,000) -> every full node serves old headers; the hash also
      cross-checks that all endpoints are on the same chain.

usage: python3 rpc-history-capability.py
"""
import importlib.util
import json
import os
import time
import urllib.error
import urllib.request

_here = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("nav", os.path.join(_here, "pools-am-nav-probe.py"))
nav = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(nav)
keccak256, sel = nav.keccak256, nav.sel

TREASURY_ETH = "0x63395eDaF74a80aa1155dB7cd9BBA976a88dEe4E"  # in-scope AmmTreasuryEthProxy
ROUTER = "0x16d104009964e694761C0bf09d7Be49B7E3C26fd"        # in-scope IporProtocolRouterProxy

ENDPOINTS = [
    "https://ethereum-rpc.publicnode.com",
    "https://eth.llamarpc.com",
    "https://eth.drpc.org",
    "https://1rpc.io/eth",
    "https://rpc.flashbots.net",
]

PIN_BLOCK = 26_705_170
PIN_LP = 30334758446188595069           # S29 / facts.pin_26705170 (OBSERVED at that block)
LIVE_LP_AT_TICK = 30346520421426792777  # this tick, 26,711,721 (OBSERVED)
DEEP_BLOCKS = [26_000_000, 20_000_000]
LOG_SPANS = [1_000_000, 200_000, 50_000, 10_000, 2_000, 500, 50]
IMPOSSIBLE_TOPIC = "0x" + keccak256(b"nyx-s38-no-such-event").hex()


def rpc(url, method, params, timeout=25):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    req = urllib.request.Request(
        url, data=body, headers={"content-type": "application/json", "user-agent": "nyx-readonly/1.0"}
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            out = json.loads(r.read())
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"HTTP {e.code}: {e.read()[:200].decode(errors='replace')}") from None
    if "error" in out:
        raise RuntimeError(str(out["error"])[:200])
    time.sleep(0.3)
    return out["result"]


def classify_hist(val):
    if val == PIN_LP:
        return "ARCHIVE-EXACT"
    if val == LIVE_LP_AT_TICK:
        return "SERVES-LATEST(stale)"
    return "OTHER"


def main():
    lp_sel = sel("getLiquidityPoolBalance()")
    for url in ENDPOINTS:
        print("=" * 78)
        print(f"# endpoint {url}")
        try:
            latest = int(rpc(url, "eth_blockNumber", []), 16)
            print(f"  latest block = {latest}")
        except Exception as e:
            print(f"  UNREACHABLE: {type(e).__name__}: {e}")
            continue

        for blk in [PIN_BLOCK] + DEEP_BLOCKS:
            try:
                v = rpc(url, "eth_call", [{"to": TREASURY_ETH, "data": lp_sel}, hex(blk)])
                iv = int(v, 16) if v not in ("0x", "") else None
                tag = classify_hist(iv) if blk == PIN_BLOCK else (
                    "DIFFERS-from-live" if iv != LIVE_LP_AT_TICK else "equals-live"
                )
                print(f"  P1/P2 getLiquidityPoolBalance @{blk:<9} = {iv}  [{tag}]")
            except Exception as e:
                print(f"  P1/P2 getLiquidityPoolBalance @{blk:<9} -> ERROR {e}")

        for span in LOG_SPANS:
            lo = latest - span
            try:
                logs = rpc(url, "eth_getLogs", [{"address": ROUTER, "fromBlock": hex(lo),
                                                 "toBlock": hex(latest), "topics": [IMPOSSIBLE_TOPIC]}])
                print(f"  P3 eth_getLogs span={span:<6} [{lo},{latest}] -> OK matches={len(logs)}")
            except Exception as e:
                print(f"  P3 eth_getLogs span={span:<6} [{lo},{latest}] -> ERROR {e}")

        try:
            blk = rpc(url, "eth_getBlockByNumber", [hex(26_000_000), False])
            print(f"  control getBlockByNumber(26,000,000) -> ts={int(blk['timestamp'], 16)} hash={blk['hash']}")
        except Exception as e:
            print(f"  control getBlockByNumber(26,000,000) -> ERROR {e}")
    print("=" * 78)
    print("# IMPOSSIBLE_TOPIC =", IMPOSSIBLE_TOPIC)


if __name__ == "__main__":
    main()
