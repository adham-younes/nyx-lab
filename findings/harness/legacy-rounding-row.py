#!/usr/bin/env python3
"""S63 row printer: turns raw fork reads into the rounding-book row.

usage: legacy-rounding-row.py LABEL X RATE_AT_REDEEM IP0 IP1 U0 U1 L0 L1 T0 T1 GAS_PROVIDE GAS_REDEEM
"""
import sys

(label, x, rate, ip0, ip1, u0, u1, l0, l1, t0, t1, g1, g2) = sys.argv[1:]
x, rate, ip0, ip1, u0, u1, l0, l1, t0, t1 = map(int, (x, rate, ip0, ip1, u0, u1, l0, l1, t0, t1))

minted = ip1 - ip0
payout = u1 - u0
lp_debit = l0 - l1
tre_debit = t0 - t1
gross = minted * rate // 10**18          # wadAssetAmount inside _calculateRedeemAmount
fee = gross * 5 * 10**15 // 10**18       # redeemFeeRate 5e15, floored
payout_wad = payout * 10**12

print(f"{label} x={x} units")
print(f"   minted={minted} wad  rate_at_redeem={rate}")
print(f"   gross={gross} wad  fee={fee} wad  net={net_wad} wad")
print(f"   payout={payout} units (payout_wad={payout_wad})  lp_debit={lp_debit} wad  treasury_debit={tre_debit} units")
print(f"   delta = payout_wad - net_wad = {payout_wad - net_wad} wad  (half-up => 0 <= delta < 5e11)")
print(f"   round-trip net = payout - x = {payout - x} units  (0.5% of x = {x * 5 // 1000} units)")
print(f"   gas: provide={g1} redeem={g2}")
