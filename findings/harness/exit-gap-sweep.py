#!/usr/bin/env python3
"""Multi-pin exit-gap sweep (S73): is trigger 3 ever violated at ANY sampled block?

All prior exit-gap tests (M-234, M-240) were single pins. A single pin cannot show
whether the half-up rounding plus the Lido rebase ever produces a block where
gross(half_up(supply*rate/1e18)) exceeds lp + bound, i.e. a pool that cannot pay a
full-supply exit. This samples N pins and reports the worst gap per lane.

  gross = (supply*rate + 5e17) // 1e18      (IporMath.division, half-up)
  gap   = lp - gross
  bound = supply//2e18 + 1                   (max over-shoot half-up can produce)
  VIOLATED when gap < -bound

Read-only eth_call at historical blocks (archive endpoint required).
No transaction, no fork, no gate op.

  NYX_RPC=https://eth.drpc.org python3 exit-gap-sweep.py <end_block> <step> <count>
"""
import json
import os
import sys
import time
import urllib.request

from Crypto.Hash import keccak

RPC = os.environ.get("NYX_RPC", "https://eth.drpc.org")
ROUTER = "0x16d104009964e694761C0bf09d7Be49B7E3C26fd"
POOLS = {
    "stETH": ("0xae7ab96520DE3A18E5e111B5EaAb095312D7fE84", "0xc40431b6C510AeB45Fbb5e21E40D49F12b0c1F0c",
              "0x63395EDAF74a80aa1155dB7Cd9BBA976a88DeE4E", 18),
    "weETH": ("0xCd5fE23C85820F7B72D0926FC9b05b43E359b7ee", "0xaC5B04988BC71bEE96f8D93040777Db3ef166125",
              "0xcC2fF2D38666723ea56c122097F6215B90d74196", 18),
    "USDC":  ("0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48", "0x7c0e72f431FD69560D951e4C04A4de3657621a88",
              "0x137000352B4ed784e8fa8815d225c713AB2e7Dc9", 6),
    "USDT":  ("0xdAC17F958D2ee523a2206206994597C13D831ec7", "0x9Bd2177027edEE300DC9F1fb88F24DB6e5e1edC6",
              "0x28BC58e600eF718B9E97d294098abecb8c96b687", 6),
}


def sel(sig):
    return "0x" + keccak.new(digest_bits=256, data=sig.encode()).hexdigest()[:8]


def word(x):
    return f"{x:064x}"


def call(to, data, blk):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "eth_call",
                       "params": [{"to": to, "data": data}, blk]}).encode()
    req = urllib.request.Request(RPC, body, {"content-type": "application/json",
                                             "user-agent": "nyx-readonly/1.0"})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=45) as r:
                res = json.load(r)
            if "result" not in res:
                raise RuntimeError(res.get("error"))
            return res["result"]
        except Exception:
            if attempt == 3:
                raise
            time.sleep(1.5 * (attempt + 1))


def lane(name, blk):
    asset, ipt, treasury, dec = POOLS[name]
    supply = int(call(ipt, sel("totalSupply()"), blk), 16)
    if dec == 18:
        lp = int(call(treasury, sel("getLiquidityPoolBalance()"), blk), 16)
    else:
        raw = call(ROUTER, sel("getAmmBalance(address)") + word(int(asset, 16)), blk)
        lp = int(raw[2 + 64 * 2:2 + 64 * 3], 16)
    rate = int(call(ROUTER, sel("getIpTokenExchangeRate(address)") + word(int(asset, 16)), blk), 16)
    gross = (supply * rate + 10 ** 18 // 2) // 10 ** 18
    return dict(supply=supply, lp=lp, rate=rate, gross=gross,
                gap=lp - gross, bound=supply // (2 * 10 ** 18) + 1)


def main():
    end = int(sys.argv[1])
    step = int(sys.argv[2]) if len(sys.argv) > 2 else 7200
    count = int(sys.argv[3]) if len(sys.argv) > 3 else 20
    pins = [end - step * i for i in range(count)]
    print(f"rpc={RPC} pins={pins[0]}..{pins[-1]} step={step} n={count}")
    worst = {k: None for k in POOLS}
    violations = []
    rows = []
    for b in pins:
        blk = hex(b)
        rec = {"block": b}
        for name in POOLS:
            try:
                rec[name] = lane(name, blk)
            except Exception as e:  # noqa: BLE001 - a transport failure is not a measurement
                rec[name] = {"error": str(e)}
        rows.append(rec)
        line = f"{b}"
        for name in POOLS:
            d = rec[name]
            if "error" in d:
                line += f"  {name}:ERR"
                continue
            line += f"  {name}:gap={d['gap']}/{d['bound']}"
            if d["gap"] < -d["bound"]:
                violations.append((b, name, d["gap"], d["bound"]))
            w = worst[name]
            if w is None or d["gap"] < w["gap"]:
                worst[name] = {"block": b, **d}
        print(line, flush=True)

    print("\n--- worst (minimum) gap per lane over the sweep ---")
    for name, w in worst.items():
        if w is None:
            print(f"{name}: no successful pin")
            continue
        trig = "VIOLATED" if w["gap"] < -w["bound"] else "ok"
        print(f"{name:6} min gap {w['gap']:>12} at block {w['block']} (bound {w['bound']}) -> {trig}"
              f"  supply={w['supply']} lp={w['lp']} rate={w['rate']}")
    print(f"\nviolations: {len(violations)}")
    for v in violations:
        print("  ", v)

    print("\n--- flow detector: distinct (supply, lp) per lane ---")
    for name in POOLS:
        seen = {(r[name].get("supply"), r[name].get("lp")) for r in rows if "error" not in r[name]}
        print(f"{name:6} distinct supply/lp pairs: {len(seen)}")
        if len(seen) > 1 and len(seen) <= 6:
            for s in sorted(seen, key=lambda x: (x[0] or 0)):
                print(f"        supply={s[0]} lp={s[1]}")

    out = os.environ.get("NYX_DUMP")
    if out:
        with open(out, "w") as f:
            json.dump(rows, f, indent=1)
        print(f"\nraw -> {out}")


if __name__ == "__main__":
    main()
