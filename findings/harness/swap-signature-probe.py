#!/usr/bin/env python3
"""S23 / swap signature binding - live read-only census of the five swap services.

Read-only: eth_call, eth_getStorageAt, eth_getCode. No transaction, no fork.

Claims under test:
  L1 each swap service is the contract S20 recorded and exposes its own version/asset
  L2 the stETH services take messageSigner from ROUTER storage (slot 1000009), i.e. a
     delegatecall-context read, not their own storage
  L3 the legacy services carry messageSigner as an immutable (same address as the router)

usage: python3 swap-signature-probe.py [block]
"""
import json, os, sys, urllib.request

RPC = os.environ.get("RPC", "https://eth.drpc.org")
ROUTER = "0x16d104009964e694761C0bf09d7Be49B7E3C26fd"
MSG_SIGNER_SLOT = 1000009  # StorageLibBaseV1: StorageId.MessageSigner (9) + 1000000
USDC = "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48"
USDT = "0xdAC17F958D2ee523a2206206994597C13D831ec7"

SERVICES = {
    "stETH openSwap": "0x0ccccdc5b809c71ce5cd298907aad117513ab361",
    "stETH closeSwap": "0xa07f30cb9797b537f7bc4739477ab3a650292734",
    "legacy openSwap": "0x4EF45ECcc64E4Bb36b9C46B9AD353855A48016d1",
    "legacy closeSwapUsdc": "0x9A9f60349E2dA59250433276B3eF474F1f69f8E8",
    "legacy closeSwapUsdt": "0x11a02a63E9142ED929B9Fd95357762Fc7bab56F9",
}

SEL = {
    "messageSigner()": "080387b4",
    "version()": "54fd4d50",
    "asset()": "38d52e0f",
    "getPoolConfiguration(address)": "6f44bb69",
    "maxSwapCollateralAmount()": "1dbd0920",
    "minLeverage()": "20f6f76f",
    "openingFeeRate()": "f9067e0f",
    "liquidationDepositAmount()": "94c72354",
    "iporPublicationFee()": "b4b0e5a8",
    "getBalancesForOpenSwap()": "6c2c986e",
    "getLiquidityPoolBalance()": "4fcf9f71",
}

STETH_TREASURY = "0x63395EDAF74a80aa1155dB7Cd9BBA976a88DeE4E"
STETH_STORAGE = "0x08a8Ec037DF2e54194B397cd7c761631440197c6"

POOL_CFG_FIELDS = ["asset", "decimals", "ammStorage", "ammTreasury", "iporPublicationFee",
                   "maxSwapCollateralAmount", "liquidationDepositAmount", "minLeverage",
                   "openingFeeRate", "openingFeeTreasuryPortionRate"]


def rpc(method, params):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    req = urllib.request.Request(RPC, body, {"content-type": "application/json",
                                             "user-agent": "curl/8.5.0"})
    with urllib.request.urlopen(req, timeout=90) as r:
        out = json.loads(r.read())
    if "error" in out:
        raise RuntimeError(f"{method}: {out['error']}")
    return out["result"]


def call(to, selector, args="", block="latest"):
    try:
        return rpc("eth_call", [{"to": to, "data": "0x" + selector + args}, block])
    except RuntimeError as e:
        return f"REVERT {e}"


def word(hexword):
    return int(hexword, 16)


def decode_pool_cfg(raw):
    if not raw.startswith("0x") or len(raw) < 2 + 64 * 10:
        return {"raw": raw}
    w = [raw[2 + 64 * i: 2 + 64 * (i + 1)] for i in range(10)]
    out = {}
    for name, val in zip(POOL_CFG_FIELDS, w):
        if name in ("asset", "ammStorage", "ammTreasury"):
            out[name] = "0x" + val[24:]
        elif name in ("decimals", "liquidationDepositAmount"):
            out[name] = word(val)
        else:
            out[name] = f"{word(val)} ({word(val) / 1e18:.6f} wad)" if word(val) > 10**12 else word(val)
    return out


def main():
    block = sys.argv[1] if len(sys.argv) > 1 else "latest"
    bn = int(rpc("eth_blockNumber", []), 16)
    print(f"# block head={bn} pin={block} rpc={RPC}")

    router_slot = rpc("eth_getStorageAt", [ROUTER, hex(MSG_SIGNER_SLOT), block])
    print(f"\n[L2] router storage[{MSG_SIGNER_SLOT}] (messageSigner) = 0x{router_slot[-40:]}")

    for name, addr in SERVICES.items():
        code = rpc("eth_getCode", [addr, block])
        own_slot = rpc("eth_getStorageAt", [addr, hex(MSG_SIGNER_SLOT), block])
        print(f"\n== {name} {addr} codesize={len(code[2:]) // 2}B")
        print(f"   version()          = {call(addr, SEL['version()'], block=block)}")
        print(f"   asset()            = {call(addr, SEL['asset()'], block=block)}")
        print(f"   messageSigner()    = {call(addr, SEL['messageSigner()'], block=block)}")
        print(f"   storage[{MSG_SIGNER_SLOT}] own-context = 0x{own_slot[-40:]}")
        if name == "legacy openSwap":
            for asset, label in ((USDC, "USDC"), (USDT, "USDT")):
                args = asset[2:].lower().rjust(64, "0")
                cfg = decode_pool_cfg(call(addr, SEL["getPoolConfiguration(address)"], args, block))
                print(f"   poolCfg[{label}] = {json.dumps(cfg)}")

    # Bound on what a captured signature can deploy (stETH pool, 18 dec)
    sw = SERVICES["stETH openSwap"]
    print("\n== stETH openSwap immutables (bound on any single signed swap)")
    for f in ("maxSwapCollateralAmount()", "minLeverage()", "openingFeeRate()",
              "liquidationDepositAmount()", "iporPublicationFee()"):
        raw = call(sw, SEL[f], block=block)
        val = word(raw[2:]) if raw.startswith("0x") and len(raw) > 2 else None
        print(f"   {f:28s} = {val} ({val / 1e18:.6f} wad)" if val is not None else f"   {f} = {raw}")
    raw = call(STETH_STORAGE, SEL["getBalancesForOpenSwap()"], block=block)
    if raw.startswith("0x") and len(raw) >= 2 + 64 * 4:
        w = [word(raw[2 + 64 * i: 2 + 64 * (i + 1)]) for i in range(4)]
        print(f"   balances: collateralPayFixed={w[0] / 1e18:.6f} notionalPayFixed={w[1] / 1e18:.6f} "
              f"collateralReceiveFixed={w[2] / 1e18:.6f} notionalReceiveFixed={w[3] / 1e18:.6f}")
    raw = call(STETH_TREASURY, SEL["getLiquidityPoolBalance()"], block=block)
    if raw.startswith("0x") and len(raw) > 2:
        print(f"   treasury LP balance = {word(raw[2:]) / 1e18:.6f} stETH")


if __name__ == "__main__":
    main()
