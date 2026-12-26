#!/usr/bin/env python3
"""s21_openswap_deposit_census: count ACTIVE swaps and sum their liquidation deposits
on the in-scope legacy storage proxies, to test the attribution hypothesis

    resid (S44/M-160, a 25-token lattice) == 25 tokens x (# ACTIVE swaps)

Rationale: the deployed Milton build has `_LIQUIDATION_DEPOSIT_AMOUNT = 25` (unit) and
`getWadLiquidationDepositAmount() = amount * 1e18`, i.e. exactly 25 token-units per swap.
The deposit is held by the contract and is not part of cPF/cRF/LP, so it shows up as the
unbooked excess of (float + AM) over the booked words -- which is what `R` measures.

READ-ONLY: eth_getStorageAt / eth_call only (archive state). No transaction, no fork.

usage: python3 openswap-deposit-census.py PIN [PIN ...]
"""
import importlib.util
import json
import os
import sys
import time
import urllib.error
import urllib.request

_here = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("nav", os.path.join(_here, "pools-am-nav-probe.py"))
nav = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(nav)
sel = nav.sel

RPC = os.environ.get("RPC", "https://eth.drpc.org")
STOR = {"USDC": "0xB3d1c1aB4D30800162da40eb18B3024154924ba5",
        "USDT": "0x364f116352EB95033D73822bA81257B8c1f5B1CE"}
LAST_SWAP_ID_SLOT = 251  # MiltonStorage: _appointedOwner (20B) | _lastSwapId (uint32)
S_PF = sel("getSwapPayFixed(uint256)").removeprefix("0x")
S_RF = sel("getSwapReceiveFixed(uint256)").removeprefix("0x")
CHUNK = 3  # drpc free plan rejects batches larger than 3
CACHE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "snapshots",
                     "resid-20261226T0605Z", "census-cache.json")


def post(payload, timeout=60, tries=6):
    req = urllib.request.Request(RPC, data=json.dumps(payload).encode(),
                                 headers={"content-type": "application/json",
                                          "user-agent": "nyx-readonly/1.0"})
    for attempt in range(tries):
        try:
            out = json.load(urllib.request.urlopen(req, timeout=timeout))
            time.sleep(0.25)
            if isinstance(out, dict):
                raise RuntimeError(str(out)[:200])
            return out
        except urllib.error.HTTPError as e:
            if e.code in (429, 502, 503) and attempt < tries - 1:
                time.sleep(2 ** attempt)
                continue
            raise
    raise RuntimeError("unreachable")


def last_swap_id(addr, pin):
    out = post([{"jsonrpc": "2.0", "id": 1, "method": "eth_getStorageAt",
                 "params": [addr, hex(LAST_SWAP_ID_SLOT), hex(pin)]}])[0]
    return (int(out["result"], 16) >> 160) & 0xFFFFFFFF


def _calls(addr, pin, ids, selector, cache):
    """Yield decoded result words per id (None when the swap is not in that container)."""
    out = {}
    cursor = 0
    while cursor < len(ids):
        batch = ids[cursor:cursor + CHUNK]
        payload = [{"jsonrpc": "2.0", "id": i, "method": "eth_call",
                    "params": [{"to": addr, "data": "0x" + selector + format(sid, "064x")}, hex(pin)]}
                   for i, sid in enumerate(batch)]
        res = sorted(post(payload), key=lambda x: x["id"])
        for sid, item in zip(batch, res):
            raw = item.get("result")
            if raw and raw != "0x" and len(raw) >= 2 + 64 * 11:
                out[sid] = [int(raw[2:][i:i + 64], 16) for i in range(0, len(raw) - 2, 64)]
        cursor += CHUNK
        if cursor % 300 == 0:
            cache.update({f"{pin}:{addr}:{k}:{selector}": v for k, v in out.items()})
            json.dump(cache, open(CACHE, "w"))
            print(f"  ...{cursor}/{len(ids)}", flush=True)
    cache.update({f"{pin}:{addr}:{k}:{selector}": v for k, v in out.items()})
    json.dump(cache, open(CACHE, "w"))
    return out


def census(addr, pin, last_id):
    """Both containers are queried for every id; a row is the real swap only when its
    id field equals the id asked for (the getter returns a zero struct for the other
    container)."""
    ids = list(range(1, last_id + 1))
    cache = json.load(open(CACHE)) if os.path.exists(CACHE) else {}

    def have(sel, i):
        return f"{pin}:{addr}:{i}:{sel}" in cache

    rows = {i: cache[f"{pin}:{addr}:{i}:{S_PF}"] for i in ids if have(S_PF, i)}
    need = [i for i in ids if i not in rows or rows[i][0] != i]
    rows.update(_calls(addr, pin, need, S_PF, cache))
    real = {i: w for i, w in rows.items() if w[0] == i}
    want = [i for i in ids if i not in real]
    rf = {i: cache[f"{pin}:{addr}:{i}:{S_RF}"] for i in want if have(S_RF, i)}
    rf.update(_calls(addr, pin, [i for i in want if i not in rf], S_RF, cache))
    real.update({i: w for i, w in rf.items() if w[0] == i})
    by = {}
    for i, w in real.items():
        by.setdefault(w[10], [0, 0])
        by[w[10]][0] += 1
        by[w[10]][1] += w[9]
    return real, by


def main():
    pins = [int(a) for a in sys.argv[1:] if a.isdigit()]
    print(f"# rpc={RPC} pins={pins}")
    for pin in pins:
        for pool, addr in STOR.items():
            n = last_swap_id(addr, pin)
            real, by = census(addr, pin, n)
            line = f"{pin} {pool}: lastSwapId={n} swaps_with_row={len(real)}"
            for st in sorted(by):
                cnt, dep = by[st]
                line += f" | state={st} n={cnt} deposit={dep / 1e18:.6f}"
            print(line, flush=True)


if __name__ == "__main__":
    main()
