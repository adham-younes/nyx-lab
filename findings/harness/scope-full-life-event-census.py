#!/usr/bin/env python3
"""Full-life event census over ALL 12 in-scope IPOR addresses (read-only).

Every prior activity census covered a window (5k / 100k blocks, S54/M-177, S55/M-180).
This one covers the whole life of the scope: one eth_getLogs filter listing all 12
addresses, no topic filter, contiguous 10,000-block windows from a pre-deploy floor to
head. Output answers: which event classes were ever emitted in the scope, by whom,
when, and how often.

RPC: rpc.mevblocker.io (keyless archive, 10k range, 10k result cap, no 10-address cap).

Usage:
  python3 scope-full-life-event-census.py abi <out.json>            # Sourcify ABIs -> topic0 map
  python3 scope-full-life-event-census.py census <start> <end> <out.jsonl> [batch]
  python3 scope-full-life-event-census.py summarize <out.jsonl> <topics.json>
"""
import json, os, sys, time, urllib.request, urllib.error

RPC = "https://rpc.mevblocker.io"
STEP = 10000
MASK = (1 << 64) - 1

# 12 in-scope addresses (S1 + S27). proxy -> impl used only for ABI lookup.
SCOPE = [
    ("0x16d104009964e694761C0bf09d7Be49B7E3C26fd", "IporProtocolRouterProxy", "0xcc735caf5354415308dbd826e9734a70b69461d6"),
    ("0x137000352B4ed784e8fa8815d225c713AB2e7Dc9", "AmmTreasuryUsdcProxy", "0x866d6c951c4b29120e5a545440280ad8d4a0eb49"),
    ("0x28BC58e600eF718B9E97d294098abecb8c96b687", "AmmTreasuryUsdtProxy", "0xabcb3ad4f5ec4f662c4e253916d952244049a82b"),
    ("0xB3d1c1aB4D30800162da40eb18B3024154924ba5", "AmmStorageUsdcProxy", "0x91c35e8edc103468692d2394b48b0b3d228f6ab1"),
    ("0x364f116352EB95033D73822bA81257B8c1f5B1CE", "AmmStorageUsdtProxy", "0x622827f76a106aa9f4399d8e2f5ff9822a593f2e"),
    ("0x63395EDAF74a80aa1155dB7Cd9BBA976a88DeE4E", "AmmTreasuryEthProxy", "0x30ae182cc30d312dd4f2824c635b8dc5f805153c"),
    ("0xcC2fF2D38666723ea56c122097F6215B90d74196", "AmmTreasuryWeEthProxy", "0xb1c0ccb170f0af6ec8ad6a8622d0136fb744f0c0"),
    ("0x77Fe3a8E8d1d73Df54Ca07674Bf1bD6C5841e3b5", "AmmStorageWeEthProxy", "0x4f4f1613e9bb13e874d1d066dfeb2aacfe84ef8c"),
    ("0x7c0e72f431FD69560D951e4C04A4de3657621a88", "ipUSDC", None),
    ("0x9Bd2177027edEE300DC9F1fb88F24DB6e5e1edC6", "ipUSDT", None),
    ("0xc40431b6C510AeB45Fbb5e21E40D49F12b0c1F0c", "ipstETH", None),
    ("0xaC5B04988BC71bEE96f8D93040777Db3ef166125", "ipweETH", None),
]
ADDRS = [a for a, _, _ in SCOPE]
LABEL = {a.lower(): n for a, n, _ in SCOPE}


# ---------------- keccak256 (pure python; no wheel needed) ----------------
RC = [0x0000000000000001, 0x0000000000008082, 0x800000000000808A, 0x8000000080008000,
      0x000000000000808B, 0x0000000080000001, 0x8000000080008081, 0x8000000000008009,
      0x000000000000008A, 0x0000000000000088, 0x0000000080008009, 0x000000008000000A,
      0x000000008000808B, 0x800000000000008B, 0x8000000000008089, 0x8000000000008003,
      0x8000000000008002, 0x8000000000000080, 0x000000000000800A, 0x800000008000000A,
      0x8000000080008081, 0x8000000000008080, 0x0000000080000001, 0x8000000080008008]
ROT = [[0, 36, 3, 41, 18], [1, 44, 10, 45, 2], [62, 6, 43, 15, 61],
       [28, 55, 25, 21, 56], [27, 20, 39, 8, 14]]


def rol(x, n):
    return ((x << n) | (x >> (64 - n))) & MASK if n else x


def keccak_f(a):
    for rnd in range(24):
        c = [a[x][0] ^ a[x][1] ^ a[x][2] ^ a[x][3] ^ a[x][4] for x in range(5)]
        d = [c[(x - 1) % 5] ^ rol(c[(x + 1) % 5], 1) for x in range(5)]
        for x in range(5):
            for y in range(5):
                a[x][y] ^= d[x]
        b = [[0] * 5 for _ in range(5)]
        for x in range(5):
            for y in range(5):
                b[y][(2 * x + 3 * y) % 5] = rol(a[x][y], ROT[x][y])
        for x in range(5):
            for y in range(5):
                a[x][y] = b[x][y] ^ ((~b[(x + 1) % 5][y]) & b[(x + 2) % 5][y])
        a[0][0] ^= RC[rnd]


def keccak256(data: bytes) -> bytes:
    rate = 136
    msg = bytearray(data) + b"\x01"
    while len(msg) % rate:
        msg.append(0)
    msg[-1] |= 0x80
    state = [[0] * 5 for _ in range(5)]
    for off in range(0, len(msg), rate):
        blk = msg[off:off + rate]
        for i in range(rate // 8):
            lane = int.from_bytes(blk[i * 8:(i + 1) * 8], "little")
            state[i % 5][i // 5] ^= lane
        keccak_f(state)
    out = b""
    for i in range(4):
        out += state[i % 5][i // 5].to_bytes(8, "little")
    return out


def sig_hash(sig: str) -> str:
    return "0x" + keccak256(sig.encode()).hex()


def selftest():
    ok = sig_hash("Transfer(address,address,uint256)") == \
        "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
    ok2 = sig_hash("Approval(address,address,uint256)") == \
        "0x8c5be1e5ebec7d5bd14f71427d1e84f3dd0314c0f7b2291e5b200ac8c7c3b925"
    ok3 = sig_hash("") == "0xc5d2460186f7233c927e7db2dcc703c0e500b653ca82273b7bfad8045d85a470"
    if not (ok and ok2 and ok3):
        raise SystemExit(f"keccak self-test FAILED: {ok} {ok2} {ok3}")
    print("keccak self-test OK (Transfer/Approval/empty)", flush=True)


# ---------------- rpc ----------------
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
        except Exception as e:
            last = f"{type(e).__name__}: {e}"
        time.sleep(2 * (i + 1))
    raise RuntimeError(f"rpc failed: {last}")


def cmd_abi(out_path):
    topics = {}
    for addr, name, impl in SCOPE:
        target = impl or addr
        url = f"https://sourcify.dev/server/v2/contract/1/{target}?fields=abi"
        try:
            with urllib.request.urlopen(url, timeout=45) as r:
                blob = json.load(r)
        except Exception as e:
            print(f"{name}: ABI fetch failed {e}", flush=True)
            continue
        abi = blob.get("abi") if isinstance(blob, dict) else blob
        n = 0
        for item in abi or []:
            if item.get("type") != "event":
                continue
            sig = f"{item['name']}({','.join(_canon(i_) for i_ in item.get('inputs', []))})"
            topics[sig_hash(sig)] = {"sig": sig, "src": name}
            n += 1
        print(f"{name} ({target}): {n} events", flush=True)
    with open(out_path, "w") as f:
        json.dump(topics, f, indent=1, sort_keys=True)
    print(f"wrote {len(topics)} distinct event signatures -> {out_path}", flush=True)


def _canon(inp):
    t = inp["type"]
    if t.startswith("tuple"):
        inner = ",".join(_canon(c) for c in inp.get("components", []))
        return f"({inner})" + t[len("tuple"):]
    return t


def cmd_census(start, end, out_path, batch=20):
    done = set()
    if os.path.exists(out_path):
        with open(out_path) as f:
            for line in f:
                try:
                    r = json.loads(line)
                except Exception:
                    continue
                if r.get("ok"):
                    done.add(r["from"])
    windows = [(b, min(b + STEP - 1, end)) for b in range(start, end + 1, STEP)]
    todo = [(a, b) for a, b in windows if a not in done]
    print(f"windows total={len(windows)} done={len(done)} todo={len(todo)}", flush=True)
    t0 = time.time()
    out = open(out_path, "a")
    errors = 0
    for i in range(0, len(todo), batch):
        chunk = todo[i:i + batch]
        payload = [{"jsonrpc": "2.0", "id": j, "method": "eth_getLogs",
                    "params": [{"fromBlock": hex(a), "toBlock": hex(b), "address": ADDRS}]}
                   for j, (a, b) in enumerate(chunk)]
        try:
            res = post(payload)
        except RuntimeError as e:
            print(f"batch error at {chunk[0][0]}: {e}", flush=True)
            errors += len(chunk)
            continue
        byid = {x["id"]: x for x in res} if isinstance(res, list) else {}
        for j, (a, b) in enumerate(chunk):
            r = byid.get(j, {})
            if "error" in r:
                print(f"window {a}-{b} error: {str(r['error'])[:160]}", flush=True)
                errors += 1
                out.write(json.dumps({"from": a, "to": b, "ok": False,
                                      "error": str(r["error"])[:200]}) + "\n")
                continue
            logs = [{"a": lg["address"].lower(), "t0": lg["topics"][0],
                     "n_topics": len(lg["topics"]), "blk": int(lg["blockNumber"], 16),
                     "tx": lg["transactionHash"]}
                    for lg in r["result"]]
            out.write(json.dumps({"from": a, "to": b, "ok": True, "n": len(logs),
                                  "logs": logs}) + "\n")
        out.flush()
        el = time.time() - t0
        print(f"{min(i + batch, len(todo))}/{len(todo)} windows, {el:.0f}s, errors={errors}",
              flush=True)
    out.close()
    print(f"DONE errors_total={errors}", flush=True)


def cmd_summarize(path, topics_path):
    topics = json.load(open(topics_path))
    agg = {}
    per_addr = {}
    windows = 0
    gaps = []                    # windows with errors
    total = 0
    prev_to = None
    for line in open(path):
        r = json.loads(line)
        if not r.get("ok"):
            gaps.append((r["from"], r["to"], r.get("error")))
            continue
        windows += 1
        if prev_to is not None and r["from"] != prev_to + 1:
            gaps.append((prev_to + 1, r["from"] - 1, "hole"))
        prev_to = r["to"]
        for lg in r["logs"]:
            total += 1
            key = (lg["a"], lg["t0"])
            e = agg.get(key)
            if e is None:
                agg[key] = {"n": 1, "first": lg["blk"], "last": lg["blk"],
                            "txs": {lg["tx"]}}
            else:
                e["n"] += 1
                e["first"] = min(e["first"], lg["blk"])
                e["last"] = max(e["last"], lg["blk"])
                e["txs"].add(lg["tx"])
            per_addr[lg["a"]] = per_addr.get(lg["a"], 0) + 1
    print(f"windows_ok={windows} logs={total} gaps={len(gaps)}")
    for g in gaps[:20]:
        print(f"  GAP {g}")
    print("\nper-address:")
    for a, n in sorted(per_addr.items(), key=lambda kv: -kv[1]):
        print(f"  {LABEL.get(a, a):28s} {a} {n}")
    rows = []
    for (a, t0), e in agg.items():
        tp = topics.get(t0, {"sig": f"UNKNOWN({t0})", "src": "?"})
        rows.append((tp["sig"], LABEL.get(a, a), e["n"], len(e["txs"]), e["first"], e["last"], tp["src"]))
    rows.sort(key=lambda r: (r[0], -r[2]))
    print(f"\n{'event':52s} {'address':28s} {'logs':>6s} {'txs':>5s} {'first':>10s} {'last':>10s} abi")
    for r in rows:
        print(f"{r[0]:52s} {r[1]:28s} {r[2]:6d} {r[3]:5d} {r[4]:10d} {r[5]:10d} {r[6]}")


if __name__ == "__main__":
    selftest()
    cmd = sys.argv[1]
    if cmd == "abi":
        cmd_abi(sys.argv[2])
    elif cmd == "census":
        cmd_census(int(sys.argv[2]), int(sys.argv[3]), sys.argv[4],
                   int(sys.argv[5]) if len(sys.argv) > 5 else 20)
    elif cmd == "summarize":
        cmd_summarize(sys.argv[2], sys.argv[3])
    else:
        raise SystemExit(__doc__)
