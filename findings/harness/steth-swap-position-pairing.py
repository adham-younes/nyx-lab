#!/usr/bin/env python3
"""stETH (BaseV1) swap position pairing — read-only.

Open question (S59 item 0b): the aggregate stETH identity reconciles (M-174/175/182),
but whether each opened position is closed exactly once has never been measured.
This harness fetches every log emitted by the IN-SCOPE router
0x16d104009964e694761C0bf09d7Be49B7E3C26fd (delegatecall target of all BaseV1
service calls, so every service event lands on this address) over its whole life and
pairs open -> close by swapId.

Read-only: eth_blockNumber / eth_getLogs only. No fork, no transaction.

Usage:
  python3 steth-swap-position-pairing.py fetch <start> <end> <out.jsonl> [batch]
  python3 steth-swap-position-pairing.py pair  <out.jsonl>
"""
import collections
import json
import os
import sys
import time
import urllib.error
import urllib.request

RPC = "https://rpc.mevblocker.io"
STEP = 10000
ROUTER = "0x16d104009964e694761c0bf09d7be49b7e3c26fd"

T_UNKNOWN = "0x8534de2e250e111b80b34e6e91e687d99262e65a434f09c1433f9a9a21335beb"
T_OPEN = "0x29267df9e90ec6126925ee936b6dc88a7da741b06bcd364f02acf9d38a7b97f7"   # OpenSwap(9-arg)
T_CLOSE6 = "0xce32d7ddca5b1d67776de259bd551dd18ed3ae4da75b77b8374e63d371fd01a0"  # CloseSwap(6-arg, BaseV1)
T_CLOSE7 = "0x419c5630beff01fc1dac4344c91200ab09a9c8883e550a75e31a391e4142dcc1"  # CloseSwap(7-arg, legacy)
T_SWAPUNWIND = "0xa9b0ec2cc51e5de0842e7860ced772c2d6f9426f0b72841595548d3557aeabf8"


def post(payload, tries=6, timeout=120):
    body = json.dumps(payload).encode()
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(RPC, data=body,
                                         headers={"content-type": "application/json",
                                                  "User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=timeout) as f:
                return json.load(f)
        except urllib.error.HTTPError as e:
            last = f"HTTP {e.code}"
        except Exception as e:  # noqa: BLE001
            last = f"{type(e).__name__}: {e}"
        time.sleep(2 * (i + 1))
    raise RuntimeError(f"rpc failed: {last}")


def cmd_fetch(start, end, out_path, batch=20, address=None, topic0=None):
    done = set()
    if os.path.exists(out_path):
        with open(out_path) as f:
            for line in f:
                try:
                    rec = json.loads(line)
                except Exception:  # noqa: BLE001
                    continue
                if rec.get("ok"):
                    done.add(rec["from"])
    windows = [(b, min(b + STEP - 1, end)) for b in range(start, end + 1, STEP)]
    todo = [(a, b) for a, b in windows if a not in done]
    print(f"windows total={len(windows)} done={len(done)} todo={len(todo)}", flush=True)
    out = open(out_path, "a")
    errors = 0
    for i in range(0, len(todo), batch):
        chunk = todo[i:i + batch]
        if address and "," in address:
            flt = {"address": address.split(",")}
        else:
            flt = {"address": address or ROUTER}
        if topic0:
            flt["topics"] = [topic0]
        payload = [{"jsonrpc": "2.0", "id": j, "method": "eth_getLogs",
                    "params": [dict(flt, fromBlock=hex(a), toBlock=hex(b))]}
                   for j, (a, b) in enumerate(chunk)]
        try:
            res = post(payload)
        except RuntimeError as e:
            print(f"batch error at {chunk[0][0]}: {e}", flush=True)
            errors += len(chunk)
            continue
        byid = {x["id"]: x for x in res} if isinstance(res, list) else {}
        for j, (a, b) in enumerate(chunk):
            rec = byid.get(j, {})
            if "error" in rec:
                errors += 1
                out.write(json.dumps({"from": a, "to": b, "ok": False,
                                      "error": str(rec["error"])[:200]}) + "\n")
                continue
            logs = [{"blk": int(lg["blockNumber"], 16),
                     "logIndex": int(lg["logIndex"], 16),
                     "tx": lg["transactionHash"],
                     "topics": lg["topics"],
                     "data": lg["data"]} for lg in rec["result"]]
            out.write(json.dumps({"from": a, "to": a + STEP - 1, "ok": True,
                                  "n": len(logs), "logs": logs}) + "\n")
            out.flush()
        print(f"  ..{chunk[-1][0]} done={i + len(chunk)}/{len(todo)} err={errors}", flush=True)
    out.close()


def words(data):
    h = data[2:] if data.startswith("0x") else data
    return [h[i:i + 64] for i in range(0, len(h), 64)]


def as_int(w):
    return int(w, 16) if w else 0


def load(path):
    logs = []
    bad = 0
    for line in open(path):
        rec = json.loads(line)
        if not rec.get("ok"):
            bad += 1
            continue
        logs.extend(rec["logs"])
    logs.sort(key=lambda x: (x["blk"], x["logIndex"]))
    return logs, bad


ASSET = {
    "0xae7ab96520de3a18e5e111b5eaab095312d7fe84": "stETH",
    "0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48": "USDC",
    "0x6b175474e89094c44da98b954eedeac495271d0f": "DAI",
    "0xdac17f958d2ee523a2206206994597c13d831ec7": "USDT",
}


def word(log, i):
    h = log["data"][2:]
    x = h[i * 64:(i + 1) * 64]
    return "0x" + x[-40:] if x else None


def cmd_ledger(router_path, open_path, close_path):
    router, bad = load(router_path)
    legacy_open, _ = load(open_path)
    legacy_close, _ = load(close_path)
    print(f"router logs={len(router)} errors={bad}")
    opens = collections.defaultdict(list)
    closes = collections.defaultdict(list)
    for log in router + legacy_open:
        if log["topics"][0] == T_OPEN:       # 15-word legacy: data[0] = inputAsset (= pool asset)
            opens[word(log, 0)].append(int(log["topics"][1], 16))
    for log in router:
        if log["topics"][0] == T_UNKNOWN:    # 17-word BaseV1: data[0]=inputAsset, data[1]=asset
            opens[word(log, 1)].append(int(log["topics"][1], 16))
    for log in router:
        if log["topics"][0] == T_CLOSE6:     # 6-arg BaseV1 close: data[0] = asset
            closes[word(log, 0)].append(int(log["topics"][1], 16))
    for log in legacy_close:
        if log["topics"][0] == T_CLOSE7:     # 7-arg legacy close: data[0] = asset
            closes[word(log, 0)].append(int(log["topics"][1], 16))

    rc = 0
    to = tc = 0
    for asset in sorted(set(opens) | set(closes), key=lambda a: ASSET.get(a, a)):
        o, c = collections.Counter(opens[asset]), collections.Counter(closes[asset])
        to += sum(o.values())
        tc += sum(c.values())
        print(f"{ASSET.get(asset, asset)}: opens={sum(o.values())} distinct={len(o)} "
              f"range={(min(o), max(o)) if o else None} | closes={sum(c.values())} "
              f"distinct={len(c)} range={(min(c), max(c)) if c else None}")
        print(f"   open_dups={sum(1 for v in o.values() if v > 1)} "
              f"close_dups={sum(1 for v in c.values() if v > 1)} "
              f"closed_no_open={sorted(set(c) - set(o))} open_no_close={sorted(set(o) - set(c))}")
        if set(c) - set(o) or set(o) - set(c) or any(v > 1 for v in list(o.values()) + list(c.values())):
            rc = 1
    print(f"TOTAL opens={to} closes={tc}")
    return rc


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    if sys.argv[1] == "fetch":
        cmd_fetch(int(sys.argv[2]), int(sys.argv[3]), sys.argv[4],
                  int(sys.argv[5]) if len(sys.argv) > 5 else 20,
                  sys.argv[6] if len(sys.argv) > 6 else None,
                  sys.argv[7] if len(sys.argv) > 7 else None)
    elif sys.argv[1] == "ledger":
        raise SystemExit(cmd_ledger(sys.argv[2], sys.argv[3], sys.argv[4]))
    else:
        raise SystemExit(__doc__)
