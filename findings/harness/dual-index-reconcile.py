#!/usr/bin/env python3
"""s102 / class C-102: DUAL-INDEX DIVERGENCE - per-bucket cursor list vs per-account index.

The same swap ledger is exposed through two independent indexes:

  bucket index   getLastOpenedSwap(uint8 tenor, uint256 direction) -> {swapId, nextSwapId,
                 previousSwapId, openSwapTimestamp}          (S128: a cursor over OPEN swaps)
  account index  getSwapsPayFixed(address,uint256,uint256) / getSwapsReceiveFixed(...) -> (totalCount, Swap[])
  record         getSwap(uint8 direction, uint256 swapId) -> Swap{id,buyer,...,idsIndex,...,state}

S128 used the account path as a *control* on one account. It never tested the property that
makes the two indexes one ledger:

  (1) the cursor's record carries the SAME (tenor, direction) as the bucket key it sits in;
  (2) the cursor is the HEAD of its list  => nextSwapId == 0;
  (3) idsIndex is the swap's POSITION in its owner's account array => accountRows[idsIndex].id == swapId;
  (4) every account row's idsIndex equals its own array position => rows[k].idsIndex == k.

(3)/(4) are the sharp ones: IPOR removes a closed swap from the account array by swap-and-pop, so if
`idsIndex` and the array position ever disagree, removing one position overwrites another account's
(or another swap's) slot - a close path that pays or frees the wrong position. A single divergence
falsifies the "one ledger, two consistent indexes" claim.

Read-only: eth_call only. Always the PROXY (rule 121). Decode by returndata LENGTH (rule 123).

    RPC=https://eth.drpc.org python3 findings/harness/dual-index-reconcile.py
"""
import json
import os
import urllib.request

RPC = os.environ.get("RPC", "https://eth.drpc.org")
UA = {"content-type": "application/json", "user-agent": "curl/8.5.0"}

POOLS = [
    ("stETH", "0x08a8Ec037DF2e54194B397cd7c761631440197c6"),
    ("weETH", "0x77Fe3a8E8d1d73Df54Ca07674Bf1bD6C5841e3B5"),
    ("USDC", "0xB3d1c1aB4D30800162da40eb18B3024154924bA5"),
    ("USDT", "0x364f116352EB95033D73822bA81257B8c1f5B1CE"),
]

SEL_LAST_OPEN = "66a40a53"   # getLastOpenedSwap(uint8,uint256)
SEL_GET_SWAP = "f1a3c63a"    # getSwap(uint8,uint256)
SEL_PF = "282ecbf0"          # getSwapsPayFixed(address,uint256,uint256)
SEL_RF = "e9c12eb1"          # getSwapsReceiveFixed(address,uint256,uint256)

PINS = [20_000_000, 22_000_000, 23_500_000]
TENORS = (0, 1, 2)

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
    return f"{int(x):064x}"


def call(to, data, block):
    try:
        return rpc("eth_call", [{"to": to, "data": "0x" + data}, hex(block)]), None
    except Exception as e:  # noqa: BLE001
        return None, str(e)[:110]


def words(ret):
    body = ret[2:]
    return [body[i:i + 64] for i in range(0, len(body), 64)]


def decode_open_item(ret):
    w = words(ret)
    if len(w) < 4:
        return None
    return {"swapId": int(w[0], 16), "nextSwapId": int(w[1], 16),
            "previousSwapId": int(w[2], 16), "openSwapTimestamp": int(w[3], 16)}


def decode_swap(ret):
    w = words(ret)
    fields = LAYOUTS.get(len(w))
    if not fields:
        return None
    out = {name: int(w[i], 16) for i, name in enumerate(fields)}
    out["buyer"] = "0x" + w[1][24:]
    out["_layout"] = len(w)
    return out


def decode_account_index(ret):
    """(uint256 totalCount, Swap[]) - all components static; size from returndata length."""
    w = words(ret)
    if len(w) < 2:
        return None
    total = int(w[0], 16)
    off = int(w[1], 16) // 32
    n = int(w[off], 16)
    if n == 0:
        return total, []
    size = (len(w) - (off + 1)) // n
    fields = LAYOUTS.get(size)
    rows = []
    for k in range(n):
        base = off + 1 + k * size
        blk = w[base:base + size]
        if not fields or len(blk) < size:
            return total, rows
        row = {name: int(blk[i], 16) for i, name in enumerate(fields)}
        rows.append({"id": row["id"], "buyer": "0x" + blk[1][24:], "tenor": row["tenor"],
                     "idsIndex": row["idsIndex"], "state": row["state"],
                     "notional": row["notional"]})
    return total, rows


def main():
    head = int(rpc("eth_blockNumber", []), 16)
    print(f"# dual-index-reconcile rpc={RPC} head={head} pins={PINS}")
    print("# invariant set: (1) bucket key == record (tenor,direction); (2) cursor is list HEAD => "
          "nextSwapId==0;\n#                 (3) accountRows[idsIndex].id == swapId; "
          "(4) rows[k].idsIndex == k")

    cells = 0
    fails = {"bucket_key": [], "head_next": [], "acct_position": [], "acct_rowpos": [],
             "acct_total": [], "state_split": [], "prev_decode": [], "prev_bucket": [],
             "prev_state": [], "prev_acct": [], "orphan_bucket": []}
    states_seen = {}
    buyers = {}
    populated = {}

    for pin in PINS:
        for name, proxy in POOLS:
            for tenor in TENORS:
                for direction in (0, 1):
                    ret, err = call(proxy, SEL_LAST_OPEN + word(tenor) + word(direction), pin)
                    if err or not ret or ret == "0x":
                        print(f"  [{pin} {name} ({tenor},{direction})] CURSOR_ERR {err or ret}")
                        continue
                    cur = decode_open_item(ret)
                    if cur["swapId"] == 0:
                        continue
                    cells += 1
                    populated.setdefault((pin, name), set()).add((tenor, direction))
                    sret, serr = call(proxy, SEL_GET_SWAP + word(direction) + word(cur["swapId"]), pin)
                    sw = decode_swap(sret) if sret and sret != "0x" else None
                    if serr or not sw:
                        print(f"  [{pin} {name} ({tenor},{direction})] getSwap({direction},"
                              f"{cur['swapId']}) UNDECODABLE {serr or sret}")
                        continue
                    states_seen.setdefault(sw["state"], 0)
                    states_seen[sw["state"]] += 1
                    buyers.setdefault((name, pin, sw["buyer"]), 0)
                    buyers[(name, pin, sw["buyer"])] += 1

                    line = (f"  [{pin} {name} ({tenor},{direction})] cursor={cur['swapId']} "
                            f"next={cur['nextSwapId']} prev={cur['previousSwapId']} | "
                            f"rec id={sw['id']} buyer={sw['buyer'][:10]}.. tenor={sw['tenor']}"
                            + (f" dir={sw['direction']}" if "direction" in sw else " dir=n/a")
                            + f" idsIndex={sw['idsIndex']} state={sw['state']}")

                    # (1) bucket key vs record
                    if sw["tenor"] != tenor or ("direction" in sw and sw["direction"] != direction):
                        fails["bucket_key"].append((pin, name, tenor, direction, cur["swapId"]))
                        line += "  !!BUCKET_KEY"
                    # (2) head invariant
                    if cur["nextSwapId"] != 0:
                        fails["head_next"].append((pin, name, tenor, direction, cur["nextSwapId"]))
                        line += "  !!HEAD_NEXT"
                    # (3)+(4) account index
                    sel = SEL_PF if direction == 0 else SEL_RF
                    aret, aerr = call(proxy, sel + word(int(sw["buyer"], 16)) + word(0)
                                      + word(sw["idsIndex"] + 2), pin)
                    if aerr or not aret or aret == "0x":
                        print(line + f"  ACCT_ERR {aerr or aret}")
                        continue
                    parsed = decode_account_index(aret)
                    if parsed is None:
                        print(line + f"  ACCT_UNDECODABLE ret={str(aret)[:40]}")
                        continue
                    total, rows = parsed
                    line += f" | acct total={total} rows={len(rows)}"
                    if total < sw["idsIndex"] + 1:
                        fails["acct_total"].append((pin, name, cur["swapId"], total, sw["idsIndex"]))
                        line += "  !!ACCT_TOTAL"
                    elif len(rows) > sw["idsIndex"] and rows[sw["idsIndex"]]["id"] != sw["id"]:
                        fails["acct_position"].append(
                            (pin, name, cur["swapId"], sw["idsIndex"], rows[sw["idsIndex"]]["id"]))
                        line += f"  !!ACCT_POS(got id {rows[sw['idsIndex']]['id']})"
                    for k, r in enumerate(rows):
                        if r["idsIndex"] != k:
                            fails["acct_rowpos"].append((pin, name, sw["buyer"], k, r["idsIndex"]))
                            line += f"  !!ROWPOS(k={k},idsIndex={r['idsIndex']})"
                            break
                    print(line)

                    # (5) one hop down the bucket list: the node the cursor names as `previous`
                    # must itself be an OPEN swap OF THE SAME BUCKET and live at its own idsIndex.
                    if cur["previousSwapId"]:
                        pret, perr = call(proxy, SEL_GET_SWAP + word(direction)
                                          + word(cur["previousSwapId"]), pin)
                        psw = decode_swap(pret) if pret and pret != "0x" else None
                        if perr or not psw:
                            fails["prev_decode"].append((pin, name, cur["previousSwapId"], perr))
                            print(f"      prev={cur['previousSwapId']} UNDECODABLE {perr}")
                        else:
                            msg = (f"      prev={cur['previousSwapId']} rec tenor={psw['tenor']}"
                                   + (f" dir={psw['direction']}" if "direction" in psw else "")
                                   + f" state={psw['state']} buyer={psw['buyer'][:10]}.."
                                   f" idsIndex={psw['idsIndex']}")
                            if psw["tenor"] != tenor or ("direction" in psw
                                                         and psw["direction"] != direction):
                                fails["prev_bucket"].append((pin, name, cur["previousSwapId"]))
                                msg += "  !!PREV_BUCKET"
                            if psw["state"] != sw["state"]:
                                fails["prev_state"].append((pin, name, cur["previousSwapId"],
                                                            psw["state"], sw["state"]))
                                msg += "  !!PREV_STATE"
                            psel = SEL_PF if direction == 0 else SEL_RF
                            part, paerr = call(proxy, psel + word(int(psw["buyer"], 16)) + word(0)
                                               + word(psw["idsIndex"] + 1), pin)
                            pparsed = decode_account_index(part) if part and part != "0x" else None
                            if paerr or not pparsed:
                                fails["prev_acct"].append((pin, name, cur["previousSwapId"], paerr))
                                msg += "  !!PREV_ACCT_ERR"
                            else:
                                ptotal, prows = pparsed
                                if ptotal < psw["idsIndex"] + 1:
                                    fails["prev_acct"].append((pin, name, cur["previousSwapId"],
                                                               "total", ptotal, psw["idsIndex"]))
                                    msg += "  !!PREV_ACCT_TOTAL"
                                elif len(prows) > psw["idsIndex"] and \
                                        prows[psw["idsIndex"]]["id"] != psw["id"]:
                                    fails["prev_acct"].append(
                                        (pin, name, cur["previousSwapId"], "pos",
                                         prows[psw["idsIndex"]]["id"]))
                                    msg += "  !!PREV_ACCT_POS"
                                else:
                                    msg += f" [acct ok total={ptotal}]"
                            print(msg)

    print("\n## account index cross-check (distinct buyers at each pin)")
    for (name, pin, buyer), n in sorted(buyers.items()):
        proxy = dict(POOLS)[name]
        for direction, sel in ((0, SEL_PF), (1, SEL_RF)):
            aret, aerr = call(proxy, sel + word(int(buyer, 16)) + word(0) + word(50), pin)
            if aerr or not aret or aret == "0x":
                print(f"  {name}@{pin} {buyer} dir={direction} ACCT_ERR {aerr or aret}")
                continue
            parsed = decode_account_index(aret)
            if parsed is None:
                print(f"  {name}@{pin} {buyer} dir={direction} UNDECODABLE")
                continue
            total, rows = parsed
            open_rows = [r for r in rows if r["state"] == 1]
            # (6) every OPEN swap in the account index must sit in a bucket whose cursor is non-zero
            for r in open_rows:
                key = (r["tenor"], direction)
                if key not in populated.get((pin, name), set()):
                    fails["orphan_bucket"].append((pin, name, buyer, r["id"], key))
            print(f"  {name}@{pin} {buyer} dir={direction} total={total} rows={len(rows)} "
                  f"open(state==1)={[r['id'] for r in open_rows]} "
                  f"buckets={sorted({(r['tenor'], direction) for r in open_rows})} "
                  f"populatedBucketsAtPin={sorted(populated.get((pin, name), set()))}"
                  + ("  !!ORPHAN_BUCKET" if any((r["tenor"], direction) not in
                                                populated.get((pin, name), set())
                                                for r in open_rows) else ""))

    print("\n## positive control: an address that never traded")
    for name, proxy in POOLS:
        aret, aerr = call(proxy, SEL_PF + word(0xDEADBEEF) + word(0) + word(5), PINS[0])
        if aerr:
            print(f"  {name} control ACCT_ERR {aerr}")
        else:
            parsed = decode_account_index(aret)
            print(f"  {name} getSwapsPayFixed(0x..DeaDBeef,0,5) -> "
                  f"{'total=%d rows=%d' % (parsed[0], len(parsed[1])) if parsed else 'undecodable'}")

    print(f"\n# cells={cells}  state values seen={states_seen}")
    for k, v in fails.items():
        print(f"# FAIL {k}: {len(v)}" + (f"  {v[:4]}" if v else ""))
    bad = sum(len(v) for v in fails.values())
    print(f"\nVERDICT {'DUAL_INDEX_CONSISTENT' if bad == 0 else 'DIVERGENCE'} "
          f"({bad} violation(s) over {cells} populated bucket cells)")


if __name__ == "__main__":
    main()
