#!/usr/bin/env python3
"""S160 / s133: read the accrual COEFFICIENT of the out-of-scope stETH AM vault from its own
deployed code and storage, instead of waiting for a deposit to infer it.

S159/M-582 left exactly one hypothesis open: the AM mark's decline is a management fee of
EXACTLY 0.3 %/yr charged on GROSS, with the falsifier "at the next gross step d_ta/dt must
step by dgross * 0.003 / 31,536,000".  That falsifier needs an event.  The deployed
PlasmaVaultFeesLib.getUnrealizedManagementFee is readable instead:

    Math.mulDiv(totalAssets_ * (blockTimestamp - feeData.lastUpdateTimestamp),
                feeData.feeInPercentage,
                365 days * 10_000)          # 365 days = 31,536,000, FEE base 1e4

so per second the fee accrues at  gross * feeInPercentage / (31,536,000 * 1e4)  and the
coefficient is a uint16 in diamond storage, not a fitted number.

  A. read PLASMA_VAULT_MANAGEMENT_FEE_DATA (erc7201 slot) -> feeAccount | feeInPercentage | lastUpdateTimestamp
  B. per pin: totalAssets(), getUnrealizedManagementFee(), block timestamp
     reconstruct gross = totalAssets + unrealizedFee  and test
        unrealizedFee == floor(gross * (t - lastUpdate) * fee / (31,536,000 * 1e4))     (residual per pin)
  C. per block: d_ta vs the floor-difference of the SAME formula (rule 193: floor the formula,
     never a per-second rate times dt) + dt histogram
  D. verdict lines: the coefficient as configured, the implied wei/s, the measured wei/s

Read-only: eth_getStorageAt / eth_call / eth_getBlockByNumber only. No tx, no fork.

  RPC=https://eth.drpc.org python3 am-management-fee-identity.py <lo> <hi>
"""
import json
import os
import sys
import urllib.request

from Crypto.Hash import keccak

RPC = os.environ.get("RPC", "https://eth.drpc.org")
AM = os.environ.get("AM", "0xb8a451107a9f87fde481d4d686247d6e43ed715e")
# erc7201:io.ipor.PlasmaVaultManagementFeeData  (PlasmaVaultStorageLib.sol)
FEE_SLOT = "0x239dd7e43331d2af55e2a25a6908f3bcec2957025f1459db97dcdc37c0003f00"
DENOM = 31_536_000 * 10_000          # 365 days * FEE_PERCENTAGE_DECIMALS_MULTIPLIER (1e4)


def sel(sig):
    k = keccak.new(digest_bits=256)
    k.update(sig.encode())
    return "0x" + k.hexdigest()[:8]


SEL_TA = sel("totalAssets()")
SEL_FEE = sel("getUnrealizedManagementFee()")


def rpc(method, params, tries=5):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    last = None
    for _ in range(tries):
        try:
            req = urllib.request.Request(RPC, body, {"content-type": "application/json",
                                                     "user-agent": "curl/8.5.0"})
            with urllib.request.urlopen(req, timeout=60) as r:
                j = json.loads(r.read())
            if "error" in j:
                last = j["error"]
                continue
            return j["result"]
        except Exception as e:      # noqa: BLE001 - retry any transport error
            last = e
    raise SystemExit(f"RPC FAILED {method} {params}: {last}")


def call(to, data, block):
    return int(rpc("eth_call", [{"to": to, "data": data}, hex(block)]), 16)


def main():
    lo, hi = int(sys.argv[1]), int(sys.argv[2])
    print(f"# am-management-fee-identity am={AM} span=[{lo},{hi}] rpc={RPC}")
    print(f"# SELECTORS totalAssets={SEL_TA} getUnrealizedManagementFee={SEL_FEE} (keccak, computed locally)")

    word = rpc("eth_getStorageAt", [AM, FEE_SLOT, "latest"])
    raw = int(word, 16)
    fee_account = "0x" + format(raw & ((1 << 160) - 1), "040x")
    fee_pct = (raw >> 160) & 0xFFFF
    last_update = (raw >> 176) & 0xFFFFFFFF
    print(f"A. slot {FEE_SLOT}")
    print(f"   word={word}")
    print(f"   feeAccount={fee_account} feeInPercentage={fee_pct} (uint16, 1e4 = 100 %) "
          f"lastUpdateTimestamp={last_update}")
    if fee_pct == 0:
        print("A. VERDICT FEE_PARAM_ZERO - the accrual is not a management fee; stop and re-classify")
        return 0

    rows = []
    for b in range(lo, hi + 1):
        ta = call(AM, SEL_TA, b)
        fee = call(AM, SEL_FEE, b)
        t = int(rpc("eth_getBlockByNumber", [hex(b), False])["timestamp"], 16)
        gross = ta + fee
        model = gross * (t - last_update) * fee_pct // DENOM
        rows.append((b, t, ta, fee, gross, model, fee - model))
        print(f"PIN {b} t={t} ta={ta} fee={fee} gross={gross} model={model} residual={fee - model}")

    print(f"# B. identity residual: max_abs={max(abs(r[6]) for r in rows)} "
          f"nonzero={sum(1 for r in rows if r[6] != 0)} of {len(rows)} pins")
    gross_set = sorted({r[4] for r in rows})
    print(f"# B. gross distinct values={len(gross_set)} {gross_set[:3]}"
          f"{' ...' if len(gross_set) > 3 else ''}")

    hist, steps, resid = {}, [], []
    for a, b in zip(rows, rows[1:]):
        dt = b[1] - a[1]
        hist[dt] = hist.get(dt, 0) + 1
        d_ta = b[2] - a[2]
        d_fee = b[3] - a[3]
        step = d_ta + d_fee                    # d(gross) == 0 expected: ta and -fee move together
        steps.append(step)
        # the code's own per-block prediction, floored on both ends (rule 193)
        pred = a[5] - b[5]
        resid.append(d_fee + pred)   # pred is negative by construction
        print(f"BLOCK {b[0]} dt={dt} d_ta={d_ta} d_fee={d_fee} d_gross={step} "
              f"pred_d_fee={-pred} residual={d_fee + pred}")
    print(f"# C. dt_histogram={sorted(hist.items())} blocks={len(steps)}")
    print(f"# C. d_gross: distinct={sorted(set(steps))} nonzero={sum(1 for s in steps if s != 0)}")
    print(f"# C. per-block formula residual: max_abs={max(abs(x) for x in resid)} "
          f"nonzero={sum(1 for x in resid if x != 0)} of {len(resid)}")

    slope = rows[-1][4] * fee_pct / DENOM
    print(f"D. configured coefficient = {fee_pct}/10000 = {fee_pct / 100:.4f} %/yr (exact integer, "
          f"read from storage, not fitted)")
    print(f"D. implied wei/s = gross * fee / 31,536,000 * 1e4^-1 = {slope:.1f}")
    span_dt = rows[-1][1] - rows[0][1]
    print(f"D. measured wei/s = (ta_hi - ta_lo)/dt = {(rows[0][2] - rows[-1][2]) / span_dt:.1f} "
          f"over {span_dt} s")
    print(f"D. s132 baseline slope was 191143182082.6 wei/s; ratio = "
          f"{slope / 191143182082.6:.12f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
