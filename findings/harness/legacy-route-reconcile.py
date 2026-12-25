#!/usr/bin/env python3
"""S22 / M-060: reconcile the legacy-route anomaly (249-gas empty revert).

Read-only: eth_getCode, eth_getStorageAt, eth_call, debug_traceCall.
No transaction, no fork.

Hypothesis under test: the S21/M-059 "249 gas, empty returndata" revert is the
Solidity ABI decoder rejecting SHORT calldata (address word encoded as 32 hex
chars instead of 64), not a protocol guard.  Control: the same selector with a
full 64-hex address word must reach the service body.

usage: python3 legacy-route-reconcile.py
"""
import json, os, urllib.request

RPC = os.environ.get("RPC", "https://eth.drpc.org")
ROUTER = "0x16d104009964e694761C0bf09d7Be49B7E3C26fd"
SERVICE = "0x912AE5D95BD86F4aE6E580a0fA14A124C998f337"
EIP1967_IMPL = "0x360894a13ba1a3210667c828492db98dca3e2076cc3735a920a3ca505d382bbc"
SEL = {"provideUsdc": "e8bd543f", "provideUsdt": "d800fe8f",
       "redeemUsdc": "4e854bd9", "redeemUsdt": "54653e97"}
CALLER = "0x00000000000000000000000000000000deadbeef"
# S17 drained 0x4a2f... style holders; use the pool's own known holder list later.
BENEFICIARY = "0x000000000000000000000000000000000000bEEF"
PINS = [26703288, 26703979, 26704174, 26704799]


def rpc(method, params):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    req = urllib.request.Request(RPC, body, {"content-type": "application/json",
                                              "user-agent": "curl/8.5.0"})
    with urllib.request.urlopen(req, timeout=90) as r:
        out = json.loads(r.read())
    if "error" in out:
        raise RuntimeError(f"{method}: {out['error']}")
    return out["result"]


def addr_word(a):
    return a[2:].lower().rjust(64, "0")


def call_data(sel, addr_word_hex, amount):
    return "0x" + SEL[sel] + addr_word_hex + hex(amount)[2:].rjust(64, "0")


def short_word(a):
    """The S21 harness bug: 24 zero hex chars + 8 address hex chars = 32."""
    return "0" * 24 + a[2:].lower()[-8:]


def eth_call(to, data, block, frm=CALLER):
    return rpc("eth_call", [{"from": frm, "to": to, "data": data}, hex(block)])


def trace(to, data, block, frm=CALLER):
    return rpc("debug_traceCall", [{"from": frm, "to": to, "data": data},
                                   hex(block), {"tracer": "callTracer"}])


def ok(label, fn):
    try:
        return label, fn()
    except Exception as e:  # noqa: BLE001 - report, never crash the sweep
        return label, f"ERROR {e}"


def main():
    out = {}
    for b in PINS:
        row = {}
        row["router_impl"] = ok("impl", lambda b=b: rpc("eth_getStorageAt", [ROUTER, EIP1967_IMPL, hex(b)]))
        row["service_code_len"] = ok("len", lambda b=b: len(rpc("eth_getCode", [SERVICE, hex(b)])))
        code = rpc("eth_getCode", [SERVICE, hex(b)]).lower()
        row["service_has_selectors"] = {k: (v in code) for k, v in SEL.items()}
        impl = rpc("eth_getStorageAt", [ROUTER, EIP1967_IMPL, hex(b)])
        impl = "0x" + impl[-40:]
        icode = rpc("eth_getCode", [impl, hex(b)]).lower()
        row["impl"] = impl
        row["impl_code_len"] = len(icode)
        row["impl_has_selectors"] = {k: (v in icode) for k, v in SEL.items()}
        out[b] = row
        print(json.dumps({b: row}, indent=1))

    print("\n=== eth_call: provideLiquidityUsdc, correct vs short calldata ===")
    for b in PINS:
        for label, word in (("correct", addr_word(BENEFICIARY)), ("short", short_word(BENEFICIARY))):
            data = call_data("provideUsdc", word, 10**18)
            print(b, label, "len_bytes=", (len(data) - 2) // 2)
            print("   ", ok("call", lambda b=b, d=data: eth_call(ROUTER, d, b)))

    print("\n=== trace: short calldata (expect decoder revert, ~250 gas) ===")
    d_short = call_data("provideUsdc", short_word(BENEFICIARY), 10**18)
    for b in PINS:
        print(b, ok("trace", lambda b=b: trace(ROUTER, d_short, b)))

    print("\n=== trace: correct calldata ===")
    d_ok = call_data("provideUsdc", addr_word(BENEFICIARY), 10**18)
    for b in PINS:
        print(b, ok("trace", lambda b=b: trace(ROUTER, d_ok, b)))

    print("\n=== control: direct call to the service, correct calldata ===")
    for b in PINS:
        print(b, ok("call", lambda b=b: eth_call(SERVICE, d_ok, b)))

    with open(os.path.join(os.path.dirname(__file__), "..", "snapshots",
                           "20261225T0405Z", "legacy-route-reconcile.json"), "w") as f:
        json.dump(out, f, indent=1)


if __name__ == "__main__":
    main()
