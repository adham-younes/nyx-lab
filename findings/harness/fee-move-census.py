#!/usr/bin/env python3
"""s115 / rule 146: enumerate EVERY withdraw-fee move from the contract's own events.

param-watch.py compares a baseline with the head, so it returns `drift=0` whenever the parameter
ends where it started and can never count the moves in between. This probe reads the WithdrawManager's
own events over an interval and prints the complete dated series, plus a COUNT.

  request  RequestFeeUpdated   topic 0x07695b29...  selector 0x103cd6c8  updateRequestFee(uint256)
  withdraw WithdrawFeeUpdated  topic 0x9a1f74ae...  selector 0xdaf635de  updateWithdrawFee(uint256)

S142/M-508 corrected the reading: there is no propose/apply protocol. The two selectors are plain setters
and the operator writes BOTH fees to the same value in consecutive transactions (nonce gap 1), so the
two events come in same-value pairs. A same-value event with no counterpart inside the window is
reported as UNPAIRED (window artefact or an in-flight second tx) - not as a pending proposal.

eth_getLogs over a range is rejected by eth.drpc.org, so the default RPC is mevblocker and the scan is
chunked (3,000 blocks). Read-only: eth_getLogs / eth_getBlockByNumber / eth_getTransactionByHash only.

usage: RPC=https://rpc.mevblocker.io python3 fee-move-census.py [from_block] [to_block]
       (defaults: from = head-5000, to = head)
"""
import json
import os
import sys
import urllib.request

RPC = os.environ.get("RPC", "https://rpc.mevblocker.io")
MANAGER = "0xad88f84c152f9a65f71472235f9e8f3f63abee79"   # in-scope stETH AM WithdrawManager
PROPOSE = "0x07695b29775442d5e4836f94223aa3460d93774d5cb9e03119815f418e2a61c4"
APPLY = "0x9a1f74aeeb037eb3d45b22a56376dadd6ba6ded25ec3727e520415f6c76768a9"
SEL_PROPOSE = "0x103cd6c8"
SEL_APPLY = "0xdaf635de"
CHUNK = 3000
WAD = 10 ** 18


def rpc(method, params):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    req = urllib.request.Request(RPC, body, {"content-type": "application/json",
                                             "user-agent": "nyx-fee-census/1.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        out = json.loads(r.read())
    if "error" in out:
        raise RuntimeError(f"{method}: {out['error']}")
    return out["result"]


def logs(lo, hi):
    out = []
    b = lo
    while b <= hi:
        top = min(b + CHUNK - 1, hi)
        out += rpc("eth_getLogs", [{"address": MANAGER, "topics": [[PROPOSE, APPLY]],
                                   "fromBlock": hex(b), "toBlock": hex(top)}])
        b = top + 1
    return out


def main():
    head = int(rpc("eth_blockNumber", []), 16)
    lo = int(sys.argv[1]) if len(sys.argv) > 1 else head - 5000
    hi = int(sys.argv[2]) if len(sys.argv) > 2 else head
    print(f"# rpc={RPC} manager={MANAGER} window=[{lo}, {hi}] head={head}")

    evs = sorted(logs(lo, hi), key=lambda e: (int(e["blockNumber"], 16), int(e["logIndex"], 16)))
    print(f"# events={len(evs)}")

    moves, pending = [], []
    for e in evs:
        blk = int(e["blockNumber"], 16)
        topic0 = e["topics"][0].lower()
        fee = int(e["data"][:66], 16) if len(e["data"]) >= 66 else None
        kind = "request" if topic0 == PROPOSE else "withdraw"
        print(f"blk {blk} {kind:7s} fee={fee} ({(fee / WAD * 100):.6f}%) "
              f"tx={e['transactionHash']}")
        if kind == "withdraw":
            moves.append((blk, fee, e["transactionHash"]))
        else:
            pending.append((blk, fee, e["transactionHash"]))

    # a propose whose fee never appears in an apply is still pending at the head
    applied = {f for _, f, _ in moves}
    unmatched = [(b, f, t) for b, f, t in pending if f not in applied]
    for b, f, t in unmatched:
        print(f"UNPAIRED blk {b} request fee={f} ({(f / WAD * 100):.6f}%) no same-value withdraw event "
              f"in window tx={t}")

    for blk, _, txh in moves[:200]:
        try:
            tx = rpc("eth_getTransactionByHash", [txh])
        except RuntimeError as e:
            print(f"# tx {txh[:18]} unavailable: {e}")
            continue
        if tx:
            print(f"tx  blk {blk} from={tx['from']} to={tx['to']} sel={tx['input'][:10]} "
                  f"nonce={int(tx['nonce'], 16)}")

    if moves:
        vals = [f for _, f, _ in moves]
        print(f"FEE-MOVES {len(moves)} withdraw-fee updates | first={moves[0][0]} last={moves[-1][0]} "
              f"min={min(vals)} ({min(vals) / WAD * 100:.6f}%) max={max(vals)} "
              f"({max(vals) / WAD * 100:.6f}%) span={max(vals) - min(vals)} wei "
              f"({(max(vals) - min(vals)) / WAD * 1e4:.1f} bp) | current={moves[-1][1]} "
              f"@ {moves[-1][0]} | unpaired={len(unmatched)}")
    else:
        print(f"FEE-MOVES 0 | no fee-update event in [{lo}, {hi}] | unpaired={len(unmatched)}")


if __name__ == "__main__":
    main()
