#!/usr/bin/env python3
"""
redeem-rounding-check.py  ——  S96 / M-347

Offline, deterministic check of the ROUNDING DIRECTION of the in-scope IPOR
redeem arithmetic. No RPC needed; it re-derives the measured on-chain `Redeem`
event of S25/M-036 case A (ipUSDC) from its own fields and proves the operator
used is IporMath.division = (x + y/2)/y  = ROUND-HALF-UP (nearest), NOT floor.

Inputs (from findings/S25-STETH-POOLS-SERVICE-STATIC.md, M-036, the decoded
router Redeem event):
  ipTokenAmount  = 49110.222371897724730839 ipUSDC  (18 dp)
  exchangeRate   = 1.318923456356705923              (1e18)
  redeemFeeRate  = 0.005                             (5e15 = 0.5%)
  asset decimals = 6 (USDC)
Measured on chain (the discriminator):
  wadAssetAmount = 64,772.624233189771580438         (18 dp)
  wadRedeemFee   = 323.863121165948857902            (18 dp)
  net (transfer) = 64,448.761112 USDC                (6 dp)

Exit 0 iff every measured field equals the NEAREST model and the gross field
differs from the FLOOR model by exactly 1 wei (the discriminator).
"""
import sys

WAD = 10**18

def div_nearest(x, y):   # IporMath.division  (half-up)
    return (x + y // 2) // y

def div_floor(x, y):     # divisionWithoutRound
    return x // y

def convertWadToAssetDecimals(v, dec):   # 6-dp branch rounds nearest
    if dec == 18:
        return v
    if dec > 18:
        return v * 10 ** (dec - 18)
    return div_nearest(v, 10 ** (18 - dec))

def convertToWad(v, dec):
    if dec == 18:
        return v
    if dec > 18:
        return div_nearest(v, 10 ** (dec - 18))
    return v * 10 ** (18 - dec)

# --- measured inputs / outputs (S25 / M-036 case A) ---
IP        = 49110222371897724730839
RATE      = 1318923456356705923
FEE_RATE  = 5000000000000000          # 0.5%
DEC       = 6
M_GROSS   = 64772624233189771580438   # measured wadAssetAmount
M_FEE     = 323863121165948857902     # measured wadRedeemFee
M_NET     = 64448761112               # measured net, 6-dp units (64,448.761112 USDC)

def model(div):
    wadAsset = div(IP * RATE, WAD)
    wadFee   = div(wadAsset * FEE_RATE, WAD)
    net      = convertWadToAssetDecimals(wadAsset - wadFee, DEC)
    return wadAsset, wadFee, net

n_gross, n_fee, n_net = model(div_nearest)
f_gross, f_fee, f_net = model(div_floor)

print("== NEAREST model (IporMath.division, half-up) ==")
print(f"  gross = {n_gross}   fee = {n_fee}   net = {n_net}")
print("== FLOOR model (divisionWithoutRound) ==")
print(f"  gross = {f_gross}   fee = {f_fee}   net = {f_net}")
print("== measured (S25/M-036) ==")
print(f"  gross = {M_GROSS}   fee = {M_FEE}   net = {M_NET}")

ok = True
def check(name, cond):
    global ok
    print(f"  [{'PASS' if cond else 'FAIL'}] {name}")
    ok = ok and cond

print("\n== discriminators ==")
check("gross == NEAREST (proves half-up, not floor)", n_gross == M_GROSS)
check("gross != FLOOR  (differs by exactly 1 wei)",   n_gross - f_gross == 1 and f_gross != M_GROSS)
check("fee   == NEAREST",  n_fee == M_FEE)
check("net   == NEAREST",  n_net == M_NET)

# worst-case redeemer over-payment bound vs the exact rational, per step:
#   gross: +0 (nearest is <= floor+1, i.e. <1 wad wei up)
#   fee:   nearest can round the fee DOWN by <0.5 wad wei (favours redeemer)
#   conv6: rounds up by <0.5e12 wad wei
print("\n== bound ==")
print("  worst-case redeemer gain vs exact, per redeem:")
print("    < 1 wei (18dp) on gross + < 0.5 wei on fee + < 0.5*10^12 wad on 6-dp conv")
print("    => < ~1 unit of smallest denom (<=2 wei 18dp / <=1e-6 USDC), vs a 0.5% fee")
print("  loop cost: each redeem pays 0.5% >= ~1e15 wei on any non-dust size => not loopable")

print("\nRESULT:", "ALL PASS - rounding is NEAREST at every step" if ok else "MISMATCH")
sys.exit(0 if ok else 2)
