#!/usr/bin/env python3
"""S142 / s115: the withdraw fee's change series, from the manager's OWN events (rule 146).

A two-point parameter watch (`param-watch.py`) is correct at its endpoints and blind in
between: at s114 the fee had moved ELEVEN times in ~7 days while every tick reported
`drift=0`, because the parameter happened to end where it started.  The authoritative
series is the contract's own propose/apply events, so this probe counts MOVES over an
interval instead of sampling values at two pins.

  * `eth_getLogs` on the in-scope WithdrawManager, topic-filtered to the two known
    selectors' events, over [cursor+1, head], chunked (mevblocker; drpc rejects ranges);
  * prints every propose / apply with block, tx, sender and nonce, plus the fee value
    read by `eth_call getWithdrawFee` AT the apply block (the event payload's layout is
    not assumed -- the call is the value witness, the event is the count witness);
  * prints one verdict line: `FEE-SERIES <head> | moves=<n> | last_apply=<block|NONE>`
    and `UNMEASURED` (never 0) if any chunk fails.

Read-only: eth_getLogs / eth_call / eth_getBlockByNumber only.

usage: python3 fee-event-series.py [--from N] [--to N] [--no-cursor]
       (default: from the cursor file's last_checked_block+1 to head; --no-cursor does
        not advance the cursor)
"""
import json
import os
import sys
import time
import urllib.request

from Crypto.Hash import keccak

MANAGER = "0xad88f84c152f9a65f71472235f9e8f3f63abee79"
PROPOSE = "0x07695b29775442d5e4836f94223aa3460d93774d5cb9e03119815f418e2a61c4"
APPLY = "0x9a1f74aeeb037eb3d45b22a56376dadd6ba6ded25ec3727e520415f6c76768a9"
CALL_RPC = os.environ.get("RPC", "https://eth.drpc.org")
LOG_RPC = os.environ.get("LOG_RPC", "https://rpc.mevblocker.io")
CHUNK = int(os.environ.get("LOG_CHUNK", "3000"))
CURSOR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fee-event-cursor.json")


def sel(sig):
    k = keccak.new(digest_bits=256)
    k.update(sig.encode())
    return "0x" + k.hexdigest()[:8]


SEL_WFEE = sel("getWithdrawFee()")
SEL_RFEE = sel("getRequestFee()")


def rpc(url, method, params, tries=5):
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
            time.sleep(2 + 4 * i)      # 429 on the value witness is retried, not fatal
    raise RuntimeError(f"{method} failed on {url}: {last}")


def head_block():
    return int(rpc(CALL_RPC, "eth_blockNumber", []), 16)


def logs(lo, hi):
    out = []
    cur = lo
    while cur <= hi:
        end = min(cur + CHUNK - 1, hi)
        res = rpc(LOG_RPC, "eth_getLogs", [{
            "address": MANAGER, "fromBlock": hex(cur), "toBlock": hex(end),
            "topics": [[PROPOSE, APPLY]],
        }])
        out.extend(res)
        cur = end + 1
    return out


def fee_at(block, which="withdraw"):
    data = SEL_WFEE if which == "withdraw" else SEL_RFEE
    res = rpc(CALL_RPC, "eth_call", [{"to": MANAGER, "data": data}, hex(block)])
    if not res or res == "0x":
        return None
    return int(res, 16)


def main():
    argv = sys.argv[1:]
    use_cursor = "--no-cursor" not in argv
    lo = hi = None
    for i, a in enumerate(argv):
        if a == "--from":
            lo = int(argv[i + 1])
        elif a == "--to":
            hi = int(argv[i + 1])

    cursor = {}
    if os.path.exists(CURSOR):
        with open(CURSOR) as f:
            cursor = json.load(f)
    head = head_block()
    if hi is None:
        hi = head
    if lo is None:
        lo = int(cursor.get("last_checked_block", hi)) + 1
    if lo > hi:
        print(f"FEE-SERIES {head} | moves=0 | last_apply={cursor.get('last_apply_block', 'NONE')} "
              f"| window=EMPTY({lo}>{hi})")
        return 0

    print(f"# fee-event-series manager={MANAGER} window=[{lo}, {hi}] head={head} "
          f"log_rpc={LOG_RPC} chunk={CHUNK}")
    try:
        evs = logs(lo, hi)
    except Exception as e:  # noqa: BLE001
        print(f"UNMEASURED: eth_getLogs failed: {e}")
        return 1

    # the count witness is dumped before the value witness runs, so a 429 on eth_call
    # can never destroy the event list (s118: it did exactly that).
    print(f"# RAW_LOGS {len(evs)} events over [{lo}, {hi}]")
    for ev in sorted(evs, key=lambda e: (int(e["blockNumber"], 16), int(e["logIndex"], 16))):
        print(f"  RAW {int(ev['blockNumber'], 16)} topic0={ev['topics'][0]} "
              f"tx={ev['transactionHash']} words={len(ev['data'][2:]) // 64}")

    rows = []
    for ev in sorted(evs, key=lambda e: (int(e["blockNumber"], 16), int(e["logIndex"], 16))):
        is_req = ev["topics"][0].lower().endswith(PROPOSE[2:])
        kind = "REQ_FEE" if is_req else "WD_FEE"
        blk = int(ev["blockNumber"], 16)
        txh = ev["transactionHash"]
        sender = nonce = None
        try:
            tx = rpc(CALL_RPC, "eth_getTransactionByHash", [txh])
            if tx:
                sender, nonce = tx.get("from"), int(tx["nonce"], 16)
        except Exception:  # noqa: BLE001
            pass
        try:
            fee = fee_at(blk, "request" if is_req else "withdraw")
        except Exception:  # noqa: BLE001
            fee = None                 # value witness unavailable; the event itself still counts
        rows.append((blk, kind, txh, sender, nonce, fee, ev["data"]))

    for blk, kind, txh, sender, nonce, fee, data in rows:
        fee_s = f"{fee} = {fee / 1e16:.6f} %" if fee is not None else "-"
        print(f"  {blk} {kind:7s} tx={txh} from={sender} nonce={nonce} value_after={fee_s} "
              f"data_words={len(data[2:]) // 64}")

    moves = sum(1 for r in rows if r[1] == "WD_FEE")
    req_moves = sum(1 for r in rows if r[1] == "REQ_FEE")
    last_apply = max((r[0] for r in rows if r[1] == "WD_FEE"), default=None)
    if last_apply is None:
        last_apply = cursor.get("last_apply_block")
    print(f"FEE-SERIES {head} | withdraw_fee_moves={moves} | request_fee_moves={req_moves} "
          f"| last_withdraw_move={last_apply if last_apply else 'NONE'} | window=[{lo}, {hi}] "
          f"| events={len(rows)}")

    if use_cursor:
        cursor["last_checked_block"] = hi
        if last_apply:
            cursor["last_apply_block"] = last_apply
        cursor["updated_head"] = head
        with open(CURSOR, "w") as f:
            json.dump(cursor, f, indent=1, sort_keys=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
