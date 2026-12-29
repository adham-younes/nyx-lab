#!/usr/bin/env python3
"""s58 / M-304..M-306: the emergency-close branch, read on the DEPLOYED-era source.

Why: `emergencyCloseSwaps*` is the only close entry point that takes no `beneficiary`
argument, and S84/M-303 recorded it as "IPOR_014, function-level gate". Two things were
never established: (a) *where* the gate lives, (b) what fee and what price the branch uses.
The deployed close-swap services are verified on Sourcify (exact_match / match, solc 0.8.26),
so the branch can be read as it was compiled, not from repo HEAD (which does not reproduce
the deployed bytecode, S1).

This harness measures, read-only (eth_call / eth_getStorageAt / eth_getCode only):

  1. the deployed immutables of the stETH close service (0xa07f30cb...) against the source
     constants -> a positive control that the Sourcify bundle is the executed code;
  2. the owner + messageSigner slots of the router (1000000 / 1000009) and of the service
     in its own context (which must be 0 -> the service reads the router's slot);
  3. reachability of the four `emergencyCloseSwaps*` and the four `closeSwaps*` selectors
     from an unprivileged EOA 0x..dEaD, with the revert reason decoded;

No transaction, no fork, no gate operation.

  RPC=https://eth.drpc.org python3 emergency-close-branch.py [block|latest]
"""
import json
import os
import sys
import time
import urllib.request

from Crypto.Hash import keccak

RPC = os.environ.get("RPC", "https://eth.drpc.org")
ROUTER = "0x16d104009964e694761C0bf09d7Be49B7E3C26fd"
FROM = "0x000000000000000000000000000000000000dEaD"
# wired close-swap services (findings/harness/wiring-watch-pin.py [B]/getConfiguration)
SERVICES = {
    "stETH": "0xa07f30cb9797b537f7bc4739477ab3a650292734",  # AssetServices[stETH].closeSwap
    "USDC": "0x9a9f60349e2da59250433276b3ef474f1f69f8e8",   # immutable ammCloseSwapServiceUsdc
    "USDT": "0x11a02a63e9142ed929b9fd95357762fc7bab56f9",   # immutable ammCloseSwapServiceUsdt
    "DAI": "0x735b3fbc2ea7fce1b4e17d9e50eceafe4e6fc3d9",    # immutable ammCloseSwapServiceDai
}
SLOT_OWNER = 1_000_000
SLOT_MESSAGE_SIGNER = 1_000_009
RI = "(uint256,uint256,uint256,int256,uint256,uint256,uint256,bytes)"
CSI = f"({RI},{RI})"


def sel(sig):
    h = keccak.new(digest_bits=256)
    h.update(sig.encode())
    return "0x" + h.digest()[:4].hex()


SEL = {
    "emergencyCloseSwapsStEth": sel(f"emergencyCloseSwapsStEth(uint256[],uint256[],{CSI})"),
    "emergencyCloseSwapsUsdc": sel(f"emergencyCloseSwapsUsdc(uint256[],uint256[],{CSI})"),
    "emergencyCloseSwapsUsdt": sel(f"emergencyCloseSwapsUsdt(uint256[],uint256[],{CSI})"),
    "emergencyCloseSwapsDai": sel(f"emergencyCloseSwapsDai(uint256[],uint256[],{CSI})"),
    "closeSwapsStEth": sel(f"closeSwapsStEth(address,uint256[],uint256[],{CSI})"),
    "closeSwapsUsdc": sel(f"closeSwapsUsdc(address,uint256[],uint256[],{CSI})"),
    "closeSwapsUsdt": sel(f"closeSwapsUsdt(address,uint256[],uint256[],{CSI})"),
    "closeSwapsDai": sel(f"closeSwapsDai(address,uint256[],uint256[],{CSI})"),
    "getPoolConfiguration": sel("getPoolConfiguration()"),
    "asset": sel("asset()"),
    "ammStorage": sel("ammStorage()"),
    "ammTreasury": sel("ammTreasury()"),
    "ammAssetManagement": sel("ammAssetManagement()"),
    "spread": sel("spread()"),
    "iporOracle": sel("iporOracle()"),
    "unwindingFeeRate": sel("unwindingFeeRate()"),
    "unwindingFeeTreasuryPortionRate": sel("unwindingFeeTreasuryPortionRate()"),
    "liquidationLegLimit": sel("liquidationLegLimit()"),
    "minLiquidationThresholdToCloseBeforeMaturityByCommunity": sel(
        "minLiquidationThresholdToCloseBeforeMaturityByCommunity()"),
    "minLiquidationThresholdToCloseBeforeMaturityByBuyer": sel(
        "minLiquidationThresholdToCloseBeforeMaturityByBuyer()"),
}


EPS = [RPC] + [e for e in os.environ.get(
    "NYX_RPC_FALLBACK",
    "https://eth-mainnet.public.blastapi.io,https://eth.drpc.org,https://rpc.mevblocker.io").split(",")
    if e and e != RPC]


def rpc(method, params):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    last = None
    for attempt in range(3):
        for ep in EPS:
            try:
                req = urllib.request.Request(ep, body, {"content-type": "application/json",
                                                        "user-agent": "curl/8.5.0"})
                with urllib.request.urlopen(req, timeout=90) as r:
                    out = json.loads(r.read())
                if "error" in out:
                    return {"__error__": out["error"]}
                return out["result"]
            except Exception as e:  # 429/403/timeout -> next endpoint, then back off
                last = e
        time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"all endpoints failed for {method}: {last}")


def w(x):
    return f"{x:064x}"


def enc_ri():
    """RiskIndicatorsInputs with every field zero and an empty signature."""
    body = "".join(w(0) for _ in range(7)) + w(8 * 32) + w(0)
    return body


def enc_empty_close_args(extra_head_words=0):
    """(uint256[] pf, uint256[] rf, CSI) or (address, uint256[] pf, uint256[] rf, CSI)."""
    ri = enc_ri()                       # 9 words
    csi = w(2 * 32) + w(2 * 32 + len(ri) // 2) + ri + ri   # 2 + 18 words
    pf = w(0)
    rf = w(0)
    head_words = 3 + extra_head_words
    off_pf = head_words * 32
    off_rf = off_pf + len(pf) // 2
    off_csi = off_rf + len(rf) // 2
    head = ""
    if extra_head_words:
        head += w(0)                    # beneficiary = 0x0
    head += w(off_pf) + w(off_rf) + w(off_csi)
    return head + pf + rf + csi


def decode_revert(data):
    if not data or data == "0x":
        return "no return data"
    b = bytes.fromhex(data[2:])
    if len(b) >= 4 and b[:4] == bytes.fromhex("08c379a0"):
        try:
            off = int.from_bytes(b[4:36], "big")
            ln = int.from_bytes(b[4 + off:4 + off + 32], "big")
            return b[4 + off + 32:4 + off + 32 + ln].decode(errors="replace")
        except Exception:
            return f"Error(string) undecodable {data[:80]}"
    if len(b) >= 4 and b[:4] == bytes.fromhex("4e487b71"):
        return f"Panic({int.from_bytes(b[4:36], 'big')})"
    return f"raw {data[:74]}"


def call(to, data, blk, frm=FROM):
    r = rpc("eth_call", [{"from": frm, "to": to, "data": data}, blk])
    if isinstance(r, dict) and "__error__" in r:
        return "REVERT", decode_revert(r["__error__"].get("data", "0x"))
    return "OK", r


def main():
    arg = sys.argv[1] if len(sys.argv) > 1 else "latest"
    blk = rpc("eth_blockNumber", []) if arg == "latest" else hex(int(arg, 0))
    print(f"# block={blk} ({int(blk, 16)}) rpc={RPC} from={FROM}")

    print("\n## 1. router storage: owner / messageSigner")
    owner = rpc("eth_getStorageAt", [ROUTER, hex(SLOT_OWNER), blk])
    msig = rpc("eth_getStorageAt", [ROUTER, hex(SLOT_MESSAGE_SIGNER), blk])
    print(f"   slot {SLOT_OWNER} (Owner)         = {owner}")
    print(f"   slot {SLOT_MESSAGE_SIGNER} (MessageSigner) = {msig}")

    print("\n## 2. stETH close service 0xa07f30cb: deployed immutables (positive control vs Sourcify)")
    for name in ("asset", "ammStorage", "ammTreasury", "ammAssetManagement", "spread", "iporOracle",
                 "unwindingFeeRate", "unwindingFeeTreasuryPortionRate", "liquidationLegLimit",
                 "minLiquidationThresholdToCloseBeforeMaturityByCommunity",
                 "minLiquidationThresholdToCloseBeforeMaturityByBuyer"):
        st, r = call(SERVICES["stETH"], SEL[name], blk)
        val = r if st == "OK" else f"{st} {r}"
        if st == "OK" and r not in ("0x", None) and len(r) == 66:
            val = f"{r} ({int(r, 16)})"
        print(f"   {name:58s} {val}")
    st, r = call(SERVICES["stETH"], SEL["getPoolConfiguration"], blk)
    print(f"   getPoolConfiguration() -> {st} {r[:202] if st == 'OK' else r}")

    print("\n## 3. service own-context messageSigner slot (must be 0 -> reads router slot via delegatecall)")
    for name, svc in SERVICES.items():
        v = rpc("eth_getStorageAt", [svc, hex(SLOT_MESSAGE_SIGNER), blk])
        print(f"   {name:5s} {svc} slot {SLOT_MESSAGE_SIGNER} = {v}")

    print("\n## 4. reachability from an unprivileged EOA (router, then service direct)")
    em = enc_empty_close_args()
    cl = enc_empty_close_args(extra_head_words=1)
    rows = []
    for name in ("emergencyCloseSwapsStEth", "emergencyCloseSwapsUsdc",
                 "emergencyCloseSwapsUsdt", "emergencyCloseSwapsDai"):
        data = SEL[name] + em[2:]
        st, r = call(ROUTER, data, blk)
        print(f"   router  {SEL[name]} {name:26s} -> {st} {r[:120]}")
        rows.append((name, "router", SEL[name], st, r))
    for name in ("closeSwapsStEth", "closeSwapsUsdc", "closeSwapsUsdt", "closeSwapsDai"):
        data = SEL[name] + cl[2:]
        st, r = call(ROUTER, data, blk)
        print(f"   router  {SEL[name]} {name:26s} -> {st} {r[:120]}")
        rows.append((name, "router", SEL[name], st, r))

    asset_of = {"emergencyCloseSwapsStEth": "stETH", "emergencyCloseSwapsUsdc": "USDC",
                "emergencyCloseSwapsUsdt": "USDT", "emergencyCloseSwapsDai": "DAI",
                "closeSwapsStEth": "stETH", "closeSwapsUsdc": "USDC",
                "closeSwapsUsdt": "USDT", "closeSwapsDai": "DAI"}
    for name, _, s, _, _ in list(rows):
        data = (cl if name.startswith("close") else em)[2:]
        svc = SERVICES[asset_of[name]]
        st, r = call(svc, SEL[name] + data, blk)
        print(f"   direct  {svc} {name:26s} -> {st} {r[:120]}")
        rows.append((name, "direct", SEL[name], st, r))

    out = {"block": blk, "owner_slot": owner, "message_signer_slot": msig,
           "probes": [{"fn": n, "path": p, "selector": s, "status": st, "result": r}
                      for n, p, s, st, r in rows]}
    if os.environ.get("NYX_OUT"):
        with open(os.environ["NYX_OUT"], "w") as f:
            json.dump(out, f, indent=1)
        print(f"\n# wrote {os.environ['NYX_OUT']}")


if __name__ == "__main__":
    main()
