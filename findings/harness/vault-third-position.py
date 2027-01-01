#!/usr/bin/env python3
"""s121: decompose the PlasmaVault's third position from its OWN accounting identity.

S146/S147 left a residual open:  totalAssets - idle - totalAssetsInMarket(14) = 2,381,988,457 wei
at block 26,754,840, read as "a vault position the ABI does not name".

The deployed source (Sourcify v2, PlasmaVault.sol) says the decomposition used was structurally
wrong.  The identity the contract actually implements is:

    totalAssets()            = _getGrossTotalAssets() - _getUnrealizedManagementFee(gross)
    _getGrossTotalAssets()   = asset.balanceOf(vault)
                             + PlasmaVaultLib.getTotalAssetsInAllMarkets()      # ONE storage word
                             + IRewardsClaimManager(rcm).balanceOf()            # only if rcm != 0

`getTotalAssetsInAllMarkets()` is a RUNNING ACCUMULATOR (PlasmaVaultLib.addToTotalAssetsInAllMarkets
is called once per updateMarketsBalances with the SUM of the deltas), not a sum over the ids a reader
happens to pick.  So the residual is not necessarily "an unnamed market": it is
    (ALLMARKETS - taim(14)) + rewardsClaimManager.balanceOf() - unrealizedManagementFee
and every term is readable.

This probe measures all of them and closes the identity with a residual, then enumerates the market
ids that have EVER appeared in a MarketBalancesUpdated(uint256[],int256) event of this vault (the
brief's instruction: enumerate from history, do not probe 0..20 again) and reconciles the accumulator
against the per-market mapping.

Sections
  A  the five terms + the gross identity residual, at the pin
  B  market ids from MarketBalancesUpdated history (deploy block found by code-presence bisect)
  C  totalAssetsInMarket(id) for every enumerated id, and the accumulator vs the sum
  D  raw storage value[m] per enumerated id (independent of the ABI / of any getter)
  E  verdict lines

Read-only: eth_call / eth_getLogs / eth_getCode / eth_getStorageAt / eth_getBlockByNumber only.
No transaction, no fork, no gate operation.

usage: RPC=https://eth.drpc.org python3 findings/harness/vault-third-position.py [block]
       LOG_RPC=... LOG_CHUNK=... NYX_OUT=<file> are honoured.
"""
import json
import os
import sys
import time
import urllib.request

from Crypto.Hash import keccak

VAULT = "0x43ee0243ea8cf02f7087d8b16c8d2007cc9c7ca2"
# PlasmaVaultStorageLib constants (verbatim from the verified source)
SLOT_ALL_MARKETS = "0x24e02552e88772b8e8fd15f3e6699ba530635ffc6b52322da922b0b497a77300"
SLOT_MARKET_TAIM = "0x656f5ca8c676f20b936e991a840e1130bdd664385322f33b6642ec86729ee600"
SLOT_RCM = "0x08c469289c3f85d9b575f3ae9be6831541ff770a06ea135aa343a4de7c962d00"

CALL_RPC = os.environ.get("RPC", "https://eth.drpc.org")
LOG_RPC = os.environ.get("LOG_RPC", "https://rpc.mevblocker.io")
CHUNK = int(os.environ.get("LOG_CHUNK", "5000"))
SCAN_FROM = int(os.environ.get("SCAN_FROM", "0"))  # 0 => use the deploy block
OUT = os.environ.get("NYX_OUT")
LINES = []


def out(s=""):
    print(s)
    LINES.append(s)


def sel(sig):
    k = keccak.new(digest_bits=256)
    k.update(sig.encode())
    return "0x" + k.hexdigest()[:8]


def topic(sig):
    k = keccak.new(digest_bits=256)
    k.update(sig.encode())
    return "0x" + k.hexdigest()


def rpc(url, method, params, tries=4):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(
                url, data=body, headers={"Content-Type": "application/json", "User-Agent": "nyx/1"}
            )
            with urllib.request.urlopen(req, timeout=45) as r:
                d = json.loads(r.read())
            if "error" in d:
                last = d["error"]
                time.sleep(1.2 * (i + 1))
                continue
            return d.get("result")
        except Exception as e:  # noqa: BLE001
            last = repr(e)
            time.sleep(1.2 * (i + 1))
    raise RuntimeError(f"{method} failed: {last}")


def call(to, data, block="latest"):
    r = rpc(CALL_RPC, "eth_call", [{"to": to, "data": data}, hex(block) if isinstance(block, int) else block])
    return int(r, 16) if r and r != "0x" else None


def raw_call(to, data, block="latest"):
    return rpc(CALL_RPC, "eth_call", [{"to": to, "data": data}, hex(block) if isinstance(block, int) else block])


def storage(addr, slot, block="latest"):
    return rpc(CALL_RPC, "eth_getStorageAt", [addr, slot, hex(block) if isinstance(block, int) else block])


def mslot(base_slot, key):
    """keccak256(abi.encode(uint256 key, uint256 base_slot)) -- mapping element slot."""
    k = keccak.new(digest_bits=256)
    k.update(int(key).to_bytes(32, "big") + int(base_slot, 16).to_bytes(32, "big"))
    return "0x" + k.hexdigest()


def word(addr, slot, block):
    v = storage(addr, slot, block)
    return int(v, 16) if v else 0


def get_logs(addr, topic0, lo, hi):
    """Chunked eth_getLogs with a retry that halves the window; returns (logs, ok)."""
    logs = []
    cur = lo
    while cur <= hi:
        end = min(cur + CHUNK - 1, hi)
        got = None
        span = end - cur + 1
        while span >= 1:
            try:
                got = rpc(
                    LOG_RPC,
                    "eth_getLogs",
                    [{"address": addr, "topics": [topic0], "fromBlock": hex(cur), "toBlock": hex(cur + span - 1)}],
                )
                break
            except Exception:  # noqa: BLE001
                span //= 2
                time.sleep(0.4)
        if got is None:
            return logs, False
        logs.extend(got)
        cur += span
    return logs, True


def main():
    head = int(rpc(CALL_RPC, "eth_blockNumber", []), 16)
    pin = int(sys.argv[1]) if len(sys.argv) > 1 else head - 1
    out(f"# vault-third-position vault={VAULT} head={head} pin={pin} call_rpc={CALL_RPC} log_rpc={LOG_RPC}")

    # ---------------- A. the five terms and the gross identity ----------------
    out("\n# A. THE TERMS AT THE PIN (every one read, none assumed)")
    total_assets = call(VAULT, sel("totalAssets()"), pin)
    unreal_fee = call(VAULT, sel("getUnrealizedManagementFee()"), pin)
    asset_raw = raw_call(VAULT, sel("asset()"), pin)
    asset = "0x" + asset_raw[-40:] if asset_raw else None
    idle = call(asset, sel("balanceOf(address)") + VAULT[2:].rjust(64, "0"), pin) if asset else None
    all_markets = word(VAULT, SLOT_ALL_MARKETS, pin)
    rcm = word(VAULT, SLOT_RCM, pin)
    rcm_bal = None
    if rcm:
        rcm_addr = "0x" + format(rcm, "040x")[-40:]
        try:
            rcm_bal = call(rcm_addr, sel("balanceOf()"), pin)
        except Exception as e:  # noqa: BLE001
            rcm_bal = f"ERR {e}"
    out(f"  asset()                            {asset}")
    out(f"  totalAssets()                      {total_assets:,}" if total_assets is not None else "  totalAssets()  ERR")
    out(f"  getUnrealizedManagementFee()       {unreal_fee:,}" if unreal_fee is not None else "  fee ERR")
    out(f"  asset.balanceOf(vault)   [idle]    {idle:,}" if idle is not None else "  idle ERR")
    out(f"  SLOT allMarkets          [acc]     {all_markets:,}   slot={SLOT_ALL_MARKETS}")
    out(f"  SLOT rewardsClaimManager           {rcm_addr if rcm else '0x0 (unset)'}")
    out(f"  rewardsClaimManager.balanceOf()    {rcm_bal if rcm_bal is None or isinstance(rcm_bal, str) else format(rcm_bal, ',')}")

    if None not in (total_assets, unreal_fee, idle):
        gross_derived = total_assets + unreal_fee          # totalAssets = gross - fee
        gross_terms = idle + all_markets + (rcm_bal if isinstance(rcm_bal, int) else 0)
        out(f"  GROSS derived  (totalAssets+fee)   {gross_derived:,}")
        out(f"  GROSS terms    (idle+acc+rcmBal)   {gross_terms:,}")
        out(f"  GROSS residual                     {gross_derived - gross_terms:+,}   "
            f"{'IDENTITY HOLDS' if gross_derived == gross_terms else 'MISMATCH'}")
        # the S146 residual, recomputed under the true identity
        taim14 = call(VAULT, sel("totalAssetsInMarket(uint256)") + format(14, "064x"), pin)
        if taim14 is not None:
            out(f"  totalAssetsInMarket(14)            {taim14:,}")
            s146 = total_assets - idle - taim14
            out(f"  S146 residual (TA-idle-taim14)     {s146:,}  (S146 quoted 2,381,988,457 at 26,754,840)")
            out(f"  ... = (acc-taim14) + rcmBal - fee  {all_markets - taim14 + (rcm_bal if isinstance(rcm_bal, int) else 0) - unreal_fee:,}"
                f"   -> {'SAME' if s146 == all_markets - taim14 + (rcm_bal if isinstance(rcm_bal, int) else 0) - unreal_fee else 'DIFFERENT'}")

    # ---------------- B. market ids from MarketBalancesUpdated history ----------------
    out("\n# B. MARKET IDS FROM MarketBalancesUpdated HISTORY (not from probing 0..20)")
    # deploy block by code-presence bisect (never a guess)
    lo, hi = 0, head
    if rpc(CALL_RPC, "eth_getCode", [VAULT, hex(lo)]) != "0x":
        deploy = lo
    else:
        while lo + 1 < hi:
            mid = (lo + hi) // 2
            if rpc(CALL_RPC, "eth_getCode", [VAULT, hex(mid)]) == "0x":
                lo = mid
            else:
                hi = mid
        deploy = hi
    out(f"  deploy block (code-presence bisect)  {deploy:,}")
    scan_from = SCAN_FROM if SCAN_FROM > 0 else deploy
    mb_u = topic("MarketBalancesUpdated(uint256[],int256)")
    out(f"  topic0 MarketBalancesUpdated         {mb_u}")
    out(f"  scanning [{scan_from:,}, {pin:,}] chunk={CHUNK} rpc={LOG_RPC}")
    t0 = time.time()
    logs, ok = get_logs(VAULT, mb_u, scan_from, pin)
    ids = {}
    if not ok:
        out("  SCAN FAILED -> UNMEASURED (never 0)")
    else:
        for lg in logs:
            try:
                data = lg["data"][2:]
                # (uint256[] marketIds, int256 delta): head at word0 = offset of array
                off = int(data[0:64], 16) * 2
                n = int(data[off:off + 64], 16)
                arr = [int(data[off + 64 + 64 * i: off + 128 + 64 * i], 16) for i in range(n)]
                d = int(data[64:128], 16)
                d = d - (1 << 256) if d >= (1 << 255) else d
            except Exception:  # noqa: BLE001
                continue
            for m in arr:
                e = ids.setdefault(m, {"n": 0, "delta": 0, "first": None, "last": None})
                e["n"] += 1
                e["delta"] += d
                b = int(lg["blockNumber"], 16)
                if e["first"] is None or b < e["first"]:
                    e["first"] = b
                if e["last"] is None or b > e["last"]:
                    e["last"] = b
        out(f"  events={len(logs)} over {time.time()-t0:.0f}s; distinct market ids={len(ids)}")
        for m in sorted(ids):
            e = ids[m]
            out(f"    id={m:<6} events={e['n']:<6} sum_delta={e['delta']:+,} first={e['first']} last={e['last']}")

    # ---------------- C. per-id mapping vs the accumulator ----------------
    out("\n# C. totalAssetsInMarket(id) FOR EVERY ENUMERATED ID vs THE ACCUMULATOR")
    total = 0
    nonzero = 0
    if ok:
        for m in sorted(ids):
            v = call(VAULT, sel("totalAssetsInMarket(uint256)") + format(m, "064x"), pin)
            if v is None:
                out(f"    id={m:<6} totalAssetsInMarket=ERR -> UNMEASURED")
                continue
            total += v
            nonzero += 1 if v else 0
            out(f"    id={m:<6} totalAssetsInMarket={v:,}")
        out(f"  SUM over enumerated ids              {total:,}")
        out(f"  SLOT allMarkets (accumulator)        {all_markets:,}")
        out(f"  accumulator - sum(per-market)        {all_markets - total:+,}   "
            f"{'ACC == SUM' if all_markets == total else 'ACC != SUM (ids missing from history or a non-market term)'}")
        out(f"  nonzero ids                          {nonzero} of {len(ids)}")

    # ---------------- D. raw storage per id, independent of any getter ----------------
    out("\n# D. RAW STORAGE value[m] PER ENUMERATED ID (independent of the ABI)")
    if ok:
        for m in sorted(ids):
            s = mslot(SLOT_MARKET_TAIM, m)
            v = word(VAULT, s, pin)
            g = call(VAULT, sel("totalAssetsInMarket(uint256)") + format(m, "064x"), pin)
            out(f"    id={m:<6} slot={s[:18]}..  value={v:,}  getter={g if g is None else format(g,',')}"
                f"  {'MATCH' if g is not None and v == g else 'DIFFER'}")

    # ---------------- E. verdict ----------------
    out("\n# E. VERDICT")
    if None not in (total_assets, unreal_fee, idle) and ok:
        acc_minus_sum = all_markets - total
        verdict = []
        if total_assets + unreal_fee == idle + all_markets + (rcm_bal if isinstance(rcm_bal, int) else 0):
            verdict.append("GROSS_IDENTITY_HOLDS")
        else:
            verdict.append("GROSS_IDENTITY_BROKEN")
        verdict.append(f"ACC_MINUS_PER_MARKET={acc_minus_sum}")
        verdict.append(f"S146_RESIDUAL={total_assets - idle - (call(VAULT, sel('totalAssetsInMarket(uint256)') + format(14,'064x'), pin) or 0)}")
        out("  THIRD-POSITION " + " | ".join(verdict))
    else:
        out("  THIRD-POSITION UNMEASURED (a section did not complete)")

    if OUT:
        os.makedirs(os.path.dirname(OUT), exist_ok=True) if os.path.dirname(OUT) else None
        open(OUT, "w").write("\n".join(LINES) + "\n")
        print(f"\n# wrote {OUT}")


if __name__ == "__main__":
    main()
