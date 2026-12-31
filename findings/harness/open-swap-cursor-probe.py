#!/usr/bin/env python3
"""Falsify H-100 (S127): is `getLastOpenedSwap` a cursor over swaps STILL OPEN, or a lifetime id?

The ABI settles the *shape* of the answer and hands us the controls for free:

    getLastOpenedSwap(uint8 tenor, uint256 direction) -> OpenSwapItem
        { swapId uint32, nextSwapId uint32, previousSwapId uint32, openSwapTimestamp uint32 }
    getLastSwapId() -> uint256                       # the lifetime counter, a DIFFERENT function
    getSwap(uint8 direction, uint256 swapId) -> Swap # full record incl. buyer, openTimestamp, state

So the hypothesis is falsifiable without any log scan:
  * if `getLastSwapId()` is monotonic while `getLastOpenedSwap` is not, they are different quantities;
  * if the swap the cursor points at is NOT in the OPEN state at that pin, H-100 is FALSIFIED;
  * if it is OPEN at the pin and CLOSED at a later pin where the cursor reads 0, H-100 is CONFIRMED.

`state` is `enum IporTypes.SwapState`; the ABI does not carry the ordinal, so this harness derives it
from the data instead of from memory: the state word of the SAME swap id is read at a pin where the
cursor points at it and at a pin where the cursor is 0, and only the transition is claimed.

Read-only: eth_call only. No transaction, no fork, no gate. Always the PROXY (rule 121).

    RPC=https://eth.drpc.org python3 findings/harness/open-swap-cursor-probe.py
"""
import json
import os
import sys
import urllib.request

RPC = os.environ.get("RPC", "https://eth.drpc.org")
UA = {"content-type": "application/json", "user-agent": "nyx/1.0 (+read-only)"}

POOLS = [
    ("stETH", "0x08a8Ec037DF2e54194B397cd7c761631440197c6"),
    ("weETH", "0x77Fe3a8E8d1d73Df54Ca07674Bf1bD6C5841e3B5"),
    ("USDC", "0xB3d1c1aB4D30800162da40eb18B3024154924bA5"),
    ("USDT", "0x364f116352EB95033D73822bA81257B8c1f5B1CE"),
]

SEL_LAST_ID = "fb1ce882"     # getLastSwapId()
SEL_LAST_OPEN = "66a40a53"   # getLastOpenedSwap(uint8,uint256)
SEL_GET_SWAP = "f1a3c63a"    # getSwap(uint8,uint256)
SEL_PF = "282ecbf0"          # getSwapsPayFixed(address,uint256,uint256)

PINS = [20_000_000, 22_000_000, 23_500_000, 24_500_000, 26_500_000]

# Two struct layouts are deployed: `AmmTypesBaseV1.Swap` (12 words, carries `direction`) on the
# stETH-era pools and `AmmTypes.Swap` (11 words, no `direction`) on USDC/USDT. The returndata length
# says which one answered, so the decoder keys off it instead of assuming one build.
LAYOUTS = {
    12: ["id", "buyer", "openTimestamp", "tenor", "direction", "idsIndex", "collateral",
         "notional", "ibtQuantity", "fixedInterestRate", "wadLiquidationDepositAmount", "state"],
    11: ["id", "buyer", "openTimestamp", "tenor", "idsIndex", "collateral",
         "notional", "ibtQuantity", "fixedInterestRate", "liquidationDepositAmount", "state"],
}


def rpc(method, params):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    req = urllib.request.Request(RPC, data=body, headers=UA)
    with urllib.request.urlopen(req, timeout=60) as r:
        out = json.loads(r.read())
    if "error" in out:
        raise RuntimeError(str(out["error"]))
    return out["result"]


def word(x):
    return f"{x:064x}"


def call(to, data, block):
    try:
        return rpc("eth_call", [{"to": to, "data": "0x" + data}, hex(block)]), None
    except Exception as e:  # noqa: BLE001
        return None, str(e)[:120]


def words(ret):
    body = ret[2:]
    return [body[i:i + 64] for i in range(0, len(body), 64)]


def decode_open_item(ret):
    w = words(ret)
    if len(w) < 4:
        return None
    return {
        "swapId": int(w[0], 16), "nextSwapId": int(w[1], 16),
        "previousSwapId": int(w[2], 16), "openSwapTimestamp": int(w[3], 16),
    }


def decode_swap(ret):
    w = words(ret)
    fields = LAYOUTS.get(len(w))
    if not fields:
        return None
    out = {name: int(w[i], 16) for i, name in enumerate(fields)}
    out["buyer"] = "0x" + w[1][24:]
    out["_layout"] = len(w)
    return out


def decode_pf(ret):
    """getSwapsPayFixed -> (uint256 totalCount, Swap[] swaps); all components static."""
    w = words(ret)
    total = int(w[0], 16)
    off = int(w[1], 16) // 32
    n = int(w[off], 16)
    rows = []
    if n == 0:
        return total, rows
    size = (len(w) - (off + 1)) // n
    fields = LAYOUTS.get(size)
    for k in range(n):
        base = off + 1 + k * size
        blk = w[base:base + size]
        if len(blk) < size or not fields:
            break
        row = {name: int(blk[i], 16) for i, name in enumerate(fields)}
        rows.append({"id": row["id"], "buyer": "0x" + blk[1][24:],
                     "openTimestamp": row["openTimestamp"], "notional": row["notional"],
                     "state": row["state"]})
    return total, rows


def main():
    head = int(rpc("eth_blockNumber", []), 16)
    pins = PINS + [head]
    print(f"# open-swap-cursor-probe rpc={RPC} head={head} pins={pins}")

    # phase A: lifetime counter vs cursor, every pin
    cursor_at = {}
    print("\n## A. getLastSwapId() (lifetime) vs getLastOpenedSwap(0,0) (cursor)")
    print(f"{'pin':>10} | {'pool':5} | {'lastSwapId':>12} | {'cursor':>6} | {'next':>6} | "
          f"{'prev':>6} | openSwapTimestamp")
    for pin in pins:
        for name, proxy in POOLS:
            lid, e1 = call(proxy, SEL_LAST_ID, pin)
            cur, e2 = call(proxy, SEL_LAST_OPEN + word(0) + word(0), pin)
            lid_v = int(lid, 16) if lid and lid != "0x" else None
            item = decode_open_item(cur) if cur and cur != "0x" else None
            if item:
                cursor_at[(name, pin)] = item
            print(f"{pin:>10} | {name:5} | {('ERR' if e1 else str(lid_v)):>12} | "
                  f"{(str(item['swapId']) if item else ('ERR' if e2 else 'n/a')):>6} | "
                  f"{(item['nextSwapId'] if item else '-'):>6} | "
                  f"{(item['previousSwapId'] if item else '-'):>6} | "
                  f"{item['openSwapTimestamp'] if item else '-'}"
                  + (f"  [{e1 or e2}]" if (e1 or e2) else ""))

    # phase B: the state of one swap id across pins - the decisive row
    print("\n## B. getSwap(0, id) for the id the cursor pointed at (state trajectory)")
    for name, proxy in POOLS:
        ids = sorted({v["swapId"] for (n, p), v in cursor_at.items() if n == name and v["swapId"]})
        if not ids:
            print(f"\n{name}: no non-zero cursor at any pin -> nothing to follow")
            continue
        target = max(ids)
        print(f"\n{name} proxy={proxy} following swap id={target}")
        buyers = {}
        for pin in pins:
            ret, err = call(proxy, SEL_GET_SWAP + word(0) + word(target), pin)
            if err:
                print(f"  {pin:>10} REVERT/ERR {err}")
                continue
            sw = decode_swap(ret)
            if not sw:
                print(f"  {pin:>10} undecodable ret={str(ret)[:40]}")
                continue
            cur = cursor_at.get((name, pin))
            buyers[pin] = sw["buyer"]
            print(f"  {pin:>10} id={sw['id']:<6} buyer={sw['buyer']} openTs={sw['openTimestamp']} "
                  f"state={sw['state']} notional={sw['notional']} "
                  f"cursor_here={cur['swapId'] if cur else 'n/a'}")
        # phase C: positive control on the account path, using a buyer we just recovered
        for pin in sorted(buyers):
            b = buyers[pin]
            if int(b, 16) == 0:
                continue
            ret, err = call(proxy, SEL_PF + word(int(b, 16)) + word(0) + word(10), pin)
            if err:
                print(f"  getSwapsPayFixed({b},0,10) @{pin} REVERT/ERR {err}")
                continue
            total, rows = decode_pf(ret)
            print(f"  getSwapsPayFixed({b},0,10) @{pin} totalCount={total} rows={len(rows)} "
                  + " ".join(f"[id={r['id']} state={r['state']}]" for r in rows[:6]))
            break

    # phase D: S127's named UNKNOWN - is a 0 on USDT/weETH "no swaps" or "another (tenor,direction) key"?
    print("\n## D. getLastOpenedSwap sweep over tenor x direction at the era pins")
    keys = [(t, d) for t in range(6) for d in (0, 1)]
    print(f"{'pin':>10} | {'pool':5} | " + " | ".join(f"({t},{d})" for t, d in keys))
    for pin in [20_000_000, 22_000_000, 23_500_000, 24_500_000]:
        for name, proxy in POOLS:
            cells = []
            for t, d in keys:
                ret, err = call(proxy, SEL_LAST_OPEN + word(t) + word(d), pin)
                if err:
                    cells.append("ERR")
                    continue
                item = decode_open_item(ret) if ret and ret != "0x" else None
                cells.append(str(item["swapId"]) if item else "-")
            print(f"{pin:>10} | {name:5} | " + " | ".join(f"{c:>5}" for c in cells))

    # phase E: the witness - for the last ids ever ISSUED, print the state word in both directions and
    # the buckets that name them. If H-100 holds, exactly the open ones appear as a bucket cursor.
    print("\n## E. witness: state of the last three ids ISSUED vs the bucket that names them")
    for pin in [20_000_000, 22_000_000, 23_500_000, 24_500_000]:
        for name, proxy in POOLS:
            lid_ret, err = call(proxy, SEL_LAST_ID, pin)
            if err or not lid_ret or lid_ret == "0x":
                print(f"\n{name} @{pin} getLastSwapId ERR {err}")
                continue
            lid = int(lid_ret, 16)
            if lid == 0:
                print(f"\n{name} @{pin} lastSwapId=0 (no swap ever issued)")
                continue
            named = {}
            for t, d in keys:
                ret, e = call(proxy, SEL_LAST_OPEN + word(t) + word(d), pin)
                item = decode_open_item(ret) if ret and ret != "0x" and not e else None
                if item and item["swapId"]:
                    named.setdefault(item["swapId"], []).append(f"({t},{d})")
            print(f"\n{name} @{pin} lastSwapId={lid} bucket_cursors="
                  + (", ".join(f"{k}:{','.join(v)}" for k, v in sorted(named.items())) or "none"))
            for sid in range(max(1, lid - 2), lid + 1):
                parts = []
                for direction in (0, 1):
                    ret, e = call(proxy, SEL_GET_SWAP + word(direction) + word(sid), pin)
                    sw = decode_swap(ret) if ret and ret != "0x" and not e else None
                    if not sw:
                        parts.append(f"dir{direction}=ERR/empty")
                    else:
                        parts.append(f"dir{direction}=id{sw['id']} state={sw['state']} "
                                     f"buyer={sw['buyer'][:10]} openTs={sw['openTimestamp']}")
                print(f"  swap {sid:>5}: " + " | ".join(parts))


if __name__ == "__main__":
    sys.exit(main())
