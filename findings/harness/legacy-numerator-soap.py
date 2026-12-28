#!/usr/bin/env python3
"""S81 / s54: compute the stETH rate numerator `N` in ANY era by replicating the lens formula.

The deployed lens (`AmmPoolsLensBaseV1` 0xce96800a, Sourcify full match, solc 0.8.26) is:

    N = treasury.getLiquidityPoolBalance() - soap
    rate = IporMath.division(N * 1e18, ipToken.totalSupply())

with `soap = soapPayFixed + soapReceiveFixed` from `SoapIndicatorLogic` over
`storage.getSoapIndicators()` and `oracle.calculateAccruedIbtPrice(asset, timestamp)`.
So the S79 "gap" `GLPB - N` is *exactly* `soap`, and the legacy era's `N` needs no lens:
both inputs (soap indicators, oracle price) answer at legacy pins, where the lens itself
reverts IPOR_017 (ASSET_NOT_SUPPORTED - a missing router-side asset registration, not state).

This harness ports the ABDK quadruple-precision math (mul/div/exp/pow_2/fromUInt/toUInt)
byte-exactly from abdk-libraries-solidity, then the InterestRates and SoapIndicatorLogic
formulas. Positive control: the port must reproduce the *measured* lens rate to the wei at
head-era pins where the lens answers.

Read-only: eth_call / eth_getBlockByNumber only.

  python3 legacy-numerator-soap.py soap <blk> [<blk> ...]     # N + rate, compared to the lens
  python3 legacy-numerator-soap.py band <blk> [<blk> ...]     # legacy-era band / payability
  NYX_OUT=<file> python3 legacy-numerator-soap.py closes <blocks.txt>   # two-column test per close
"""
import json
import os
import sys
import time
import urllib.request

from Crypto.Hash import keccak

RPC = os.environ.get("NYX_RPC", "https://eth.drpc.org")
ROUTER = "0x16d104009964e694761C0bf09d7Be49B7E3C26fd"
STOR = "0x08a8Ec037DF2e54194B397cd7c761631440197c6"
ST_TRE = "0x63395EDAF74a80aa1155dB7Cd9BBA976a88DeE4E"
IPSTETH = "0xc40431b6C510AeB45Fbb5e21E40D49F12b0c1F0c"
STETH = "0xae7ab96520DE3A18E5e111B5EaAb095312D7fE84"
ORACLE = "0x421C69EAa54646294Db30026aeE80D01988a6876"
YEAR_IN_SECONDS = 31_536_000
WAD = 10 ** 18

# ---------------------------------------------------------------- ABDK quad port
M112 = (1 << 112) - 1
M128 = (1 << 128) - 1
SIGN128 = 0x80000000000000000000000000000000
EXP_MASK = 0x7FFF
Q_ONE = 0x3FFF0000000000000000000000000000
LN2 = 0x3FFF71547652B82FE1777D0FFDA0D23A

POW2_STEPS = [
    (0x80000000000000000000000000000000, 0x16A09E667F3BCC908B2FB1366EA957D3E),
    (0x40000000000000000000000000000000, 0x1306FE0A31B7152DE8D5A46305C85EDEC),
    (0x20000000000000000000000000000000, 0x1172B83C7D517ADCDF7C8C50EB14A791F),
    (0x10000000000000000000000000000000, 0x10B5586CF9890F6298B92B71842A98363),
    (0x8000000000000000000000000000000, 0x1059B0D31585743AE7C548EB68CA417FD),
    (0x4000000000000000000000000000000, 0x102C9A3E778060EE6F7CACA4F7A29BDE8),
    (0x2000000000000000000000000000000, 0x10163DA9FB33356D84A66AE336DCDFA3F),
    (0x1000000000000000000000000000000, 0x100B1AFA5ABCBED6129AB13EC11DC9543),
    (0x800000000000000000000000000000, 0x10058C86DA1C09EA1FF19D294CF2F679B),
    (0x400000000000000000000000000000, 0x1002C605E2E8CEC506D21BFC89A23A00F),
    (0x200000000000000000000000000000, 0x100162F3904051FA128BCA9C55C31E5DF),
    (0x100000000000000000000000000000, 0x1000B175EFFDC76BA38E31671CA939725),
    (0x80000000000000000000000000000, 0x100058BA01FB9F96D6CACD4B180917C3D),
    (0x40000000000000000000000000000, 0x10002C5CC37DA9491D0985C348C68E7B3),
    (0x20000000000000000000000000000, 0x1000162E525EE054754457D5995292026),
    (0x10000000000000000000000000000, 0x10000B17255775C040618BF4A4ADE83FC),
    (0x8000000000000000000000000000, 0x1000058B91B5BC9AE2EED81E9B7D4CFAB),
    (0x4000000000000000000000000000, 0x100002C5C89D5EC6CA4D7C8ACC017B7C9),
    (0x2000000000000000000000000000, 0x10000162E43F4F831060E02D839A9D16D),
    (0x1000000000000000000000000000, 0x100000B1721BCFC99D9F890EA06911763),
    (0x800000000000000000000000000, 0x10000058B90CF1E6D97F9CA14DBCC1628),
    (0x400000000000000000000000000, 0x1000002C5C863B73F016468F6BAC5CA2B),
    (0x200000000000000000000000000, 0x100000162E430E5A18F6119E3C02282A5),
    (0x100000000000000000000000000, 0x1000000B1721835514B86E6D96EFD1BFE),
    (0x80000000000000000000000000, 0x100000058B90C0B48C6BE5DF846C5B2EF),
    (0x40000000000000000000000000, 0x10000002C5C8601CC6B9E94213C72737A),
    (0x20000000000000000000000000, 0x1000000162E42FFF037DF38AA2B219F06),
    (0x10000000000000000000000000, 0x10000000B17217FBA9C739AA5819F44F9),
    (0x8000000000000000000000000, 0x1000000058B90BFCDEE5ACD3C1CEDC823),
    (0x4000000000000000000000000, 0x100000002C5C85FE31F35A6A30DA1BE50),
    (0x2000000000000000000000000, 0x10000000162E42FF0999CE3541B9FFFCF),
    (0x1000000000000000000000000, 0x100000000B17217F80F4EF5AADDA45554),
    (0x800000000000000000000000, 0x10000000058B90BFBF8479BD5A81B51AD),
    (0x400000000000000000000000, 0x1000000002C5C85FDF84BD62AE30A74CC),
    (0x200000000000000000000000, 0x100000000162E42FEFB2FED257559BDAA),
    (0x100000000000000000000000, 0x1000000000B17217F7D5A7716BBA4A9AE),
    (0x80000000000000000000000, 0x100000000058B90BFBE9DDBAC5E109CCE),
    (0x40000000000000000000000, 0x10000000002C5C85FDF4B15DE6F17EB0D),
    (0x20000000000000000000000, 0x1000000000162E42FEFA494F1478FDE05),
    (0x10000000000000000000000, 0x10000000000B17217F7D20CF927C8E94C),
    (0x8000000000000000000000, 0x1000000000058B90BFBE8F71CB4E4B33D),
    (0x4000000000000000000000, 0x100000000002C5C85FDF477B662B26945),
    (0x2000000000000000000000, 0x10000000000162E42FEFA3AE53369388C),
    (0x1000000000000000000000, 0x100000000000B17217F7D1D351A389D40),
    (0x800000000000000000000, 0x10000000000058B90BFBE8E8B2D3D4EDE),
    (0x400000000000000000000, 0x1000000000002C5C85FDF4741BEA6E77E),
    (0x200000000000000000000, 0x100000000000162E42FEFA39FE95583C2),
    (0x100000000000000000000, 0x1000000000000B17217F7D1CFB72B45E1),
    (0x80000000000000000000, 0x100000000000058B90BFBE8E7CC35C3F0),
    (0x40000000000000000000, 0x10000000000002C5C85FDF473E242EA38),
    (0x20000000000000000000, 0x1000000000000162E42FEFA39F02B772C),
    (0x10000000000000000000, 0x10000000000000B17217F7D1CF7D83C1A),
    (0x8000000000000000000, 0x1000000000000058B90BFBE8E7BDCBE2E),
    (0x4000000000000000000, 0x100000000000002C5C85FDF473DEA871F),
    (0x2000000000000000000, 0x10000000000000162E42FEFA39EF44D91),
    (0x1000000000000000000, 0x100000000000000B17217F7D1CF79E949),
    (0x800000000000000000, 0x10000000000000058B90BFBE8E7BCE544),
    (0x400000000000000000, 0x1000000000000002C5C85FDF473DE6ECA),
    (0x200000000000000000, 0x100000000000000162E42FEFA39EF366F),
    (0x100000000000000000, 0x1000000000000000B17217F7D1CF79AFA),
    (0x80000000000000000, 0x100000000000000058B90BFBE8E7BCD6D),
    (0x40000000000000000, 0x10000000000000002C5C85FDF473DE6B2),
    (0x20000000000000000, 0x1000000000000000162E42FEFA39EF358),
    (0x10000000000000000, 0x10000000000000000B17217F7D1CF79AB),
    (0x8000000000000000, 0x1000000000000000058B90BFBE8E7BCD5),
    (0x4000000000000000, 0x100000000000000002C5C85FDF473DE6A),
    (0x2000000000000000, 0x10000000000000000162E42FEFA39EF34),
    (0x1000000000000000, 0x100000000000000000B17217F7D1CF799),
    (0x800000000000000, 0x10000000000000000058B90BFBE8E7BCC),
    (0x400000000000000, 0x1000000000000000002C5C85FDF473DE5),
    (0x200000000000000, 0x100000000000000000162E42FEFA39EF2),
    (0x100000000000000, 0x1000000000000000000B17217F7D1CF78),
    (0x80000000000000, 0x100000000000000000058B90BFBE8E7BB),
    (0x40000000000000, 0x10000000000000000002C5C85FDF473DD),
    (0x20000000000000, 0x1000000000000000000162E42FEFA39EE),
    (0x10000000000000, 0x10000000000000000000B17217F7D1CF6),
    (0x8000000000000, 0x1000000000000000000058B90BFBE8E7A),
    (0x4000000000000, 0x100000000000000000002C5C85FDF473C),
    (0x2000000000000, 0x10000000000000000000162E42FEFA39D),
    (0x1000000000000, 0x100000000000000000000B17217F7D1CE),
    (0x800000000000, 0x10000000000000000000058B90BFBE8E6),
    (0x400000000000, 0x1000000000000000000002C5C85FDF472),
    (0x200000000000, 0x100000000000000000000162E42FEFA38),
    (0x100000000000, 0x1000000000000000000000B17217F7D1B),
    (0x80000000000, 0x100000000000000000000058B90BFBE8D),
    (0x40000000000, 0x10000000000000000000002C5C85FDF46),
    (0x20000000000, 0x1000000000000000000000162E42FEFA2),
    (0x10000000000, 0x10000000000000000000000B17217F7D0),
    (0x8000000000, 0x1000000000000000000000058B90BFBE7),
    (0x4000000000, 0x100000000000000000000002C5C85FDF3),
    (0x2000000000, 0x10000000000000000000000162E42FEF9),
    (0x1000000000, 0x100000000000000000000000B17217F7C),
    (0x800000000, 0x10000000000000000000000058B90BFBD),
    (0x400000000, 0x1000000000000000000000002C5C85FDE),
    (0x200000000, 0x100000000000000000000000162E42FEE),
    (0x100000000, 0x1000000000000000000000000B17217F6),
    (0x80000000, 0x100000000000000000000000058B90BFA),
    (0x40000000, 0x10000000000000000000000002C5C85FC),
    (0x20000000, 0x1000000000000000000000000162E42FD),
    (0x10000000, 0x10000000000000000000000000B17217E),
    (0x8000000, 0x1000000000000000000000000058B90BE),
    (0x4000000, 0x100000000000000000000000002C5C85E),
    (0x2000000, 0x10000000000000000000000000162E42E),
    (0x1000000, 0x100000000000000000000000000B17216),
    (0x800000, 0x10000000000000000000000000058B90A),
    (0x400000, 0x1000000000000000000000000002C5C84),
    (0x200000, 0x100000000000000000000000000162E41),
    (0x100000, 0x1000000000000000000000000000B1720),
    (0x80000, 0x100000000000000000000000000058B8F),
    (0x40000, 0x10000000000000000000000000002C5C7),
    (0x20000, 0x1000000000000000000000000000162E3),
    (0x10000, 0x10000000000000000000000000000B171),
    (0x8000, 0x1000000000000000000000000000058B8),
    (0x4000, 0x100000000000000000000000000002C5B),
    (0x2000, 0x10000000000000000000000000000162D),
    (0x1000, 0x100000000000000000000000000000B16),
    (0x800, 0x10000000000000000000000000000058A),
    (0x400, 0x1000000000000000000000000000002C4),
    (0x200, 0x100000000000000000000000000000161),
    (0x100, 0x1000000000000000000000000000000B0),
    (0x80, 0x100000000000000000000000000000057),
    (0x40, 0x10000000000000000000000000000002B),
    (0x20, 0x100000000000000000000000000000015),
    (0x10, 0x10000000000000000000000000000000A),
    (0x8, 0x100000000000000000000000000000004),
    (0x4, 0x100000000000000000000000000000001),
]


def _msb(x):
    return x.bit_length() - 1


def q_from_uint(x):
    if x == 0:
        return 0
    m = _msb(x)
    r = x << (112 - m) if m < 112 else x >> (m - 112)
    return (r & M112) | ((16383 + m) << 112)


def q_to_uint(q):
    e = (q >> 112) & EXP_MASK
    if e < 16383:
        return 0
    r = (q & M112) | (1 << 112)
    if e < 16495:
        r >>= 16495 - e
    elif e > 16495:
        r <<= e - 16495
    return r


def q_mul(x, y):
    xe, ye = (x >> 112) & EXP_MASK, (y >> 112) & EXP_MASK
    if xe == EXP_MASK or ye == EXP_MASK:
        raise ValueError("quad special value in mul")
    xs, ys = x & M112, y & M112
    if xe == 0:
        xe = 1
    else:
        xs |= 1 << 112
    if ye == 0:
        ye = 1
    else:
        ys |= 1 << 112
    xs *= ys
    if xs == 0:
        return 0
    xe += ye
    if xs >= 1 << 225:
        m = 225
    elif xs >= 1 << 224:
        m = 224
    else:
        m = _msb(xs)
    if xe + m < 16496:
        return 0
    if xe + m < 16608:
        xs = xs >> (16496 - xe) if xe < 16496 else (xs << (xe - 16496) if xe > 16496 else xs)
        xe = 0
    else:
        if m > 112:
            xs >>= m - 112
        elif m < 112:
            xs <<= 112 - m
        xs &= M112
        xe = xe + m - 16607
    return (((x ^ y) & SIGN128) | (xe << 112) | xs) & M128


def q_div(x, y):
    xe, ye = (x >> 112) & EXP_MASK, (y >> 112) & EXP_MASK
    if xe == EXP_MASK or ye == EXP_MASK or (y & 0x7FFFFFFFFFFFFFFFFFFFFFFFFFFFFFFF) == 0:
        raise ValueError("quad special value in div")
    ys = y & M112
    if ye == 0:
        ye = 1
    else:
        ys |= 1 << 112
    xs = x & M112
    if xe == 0:
        if xs != 0:
            shift = 226 - _msb(xs)
            xs <<= shift
            xe = 1
            ye += shift - 114
    else:
        xs = (xs | (1 << 112)) << 114
    xs //= ys
    if xs == 0:
        return 0
    if xs >= 1 << 115:
        m = _msb(xs)
    elif xs >= 1 << 114:
        m = 114
    elif xs >= 1 << 113:
        m = 113
    else:
        m = 112
    if xe + m > ye + 16497:
        xe, xs = EXP_MASK, 0
    elif xe + m + 16380 < ye:
        xe, xs = 0, 0
    elif xe + m + 16268 < ye:
        if xe + 16380 > ye:
            xs <<= xe + 16380 - ye
        elif xe + 16380 < ye:
            xs >>= ye - xe - 16380
        xe = 0
    else:
        if m > 112:
            xs >>= m - 112
        xs &= M112
        xe = xe + m + 16269 - ye
    return (((x ^ y) & SIGN128) | (xe << 112) | xs) & M128


def q_pow2(x):
    x_negative = x > SIGN128
    xe = (x >> 112) & EXP_MASK
    xs = x & M112
    if xe > 16397:
        raise ValueError("pow_2 overflow range")
    if xe < 16255:
        return Q_ONE
    if xe == 0:
        xe = 1
    else:
        xs |= 1 << 112
    if xe > 16367:
        xs <<= xe - 16367
    elif xe < 16367:
        xs >>= 16367 - xe
    if x_negative and xs > 0x406E00000000000000000000000000000000:
        return 0
    if not x_negative and xs > 0x3FFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFF:
        raise ValueError("pow_2 infinity")
    res_exp = xs >> 128
    xs &= (1 << 128) - 1
    if x_negative and xs != 0:
        xs = (~xs) & ((1 << 128) - 1)
        res_exp += 1
    sig = 1 << 127
    for mask, mult in POW2_STEPS:
        if xs & mask:
            sig = (sig * mult) >> 128
    if not x_negative:
        sig = (sig >> 15) & M112
        res_exp += 0x3FFF
    elif res_exp <= 0x3FFE:
        sig = (sig >> 15) & M112
        res_exp = 0x3FFF - res_exp
    else:
        sig >>= res_exp - 16367
        res_exp = 0
    return ((res_exp << 112) | sig) & M128


def q_exp(x):
    return q_pow2(q_mul(x, LN2))


# ---------------------------------------------------------------- protocol math
def to_quad(number, decimals):
    if number % decimals > 0:
        number += 1
    return q_div(q_from_uint(number), q_from_uint(decimals))


def to_wad(q):
    return q_to_uint(q_mul(q, q_from_uint(WAD)))


def ipor_division(x, y):
    return (x + y // 2) // y


def add_continuous_compound(value, ipm):
    years = ipor_division(ipm, YEAR_IN_SECONDS)
    return to_wad(q_mul(to_quad(value, WAD), q_exp(to_quad(years, WAD))))


def interest(value, ipm):
    return add_continuous_compound(value, ipm) - value


def hypothetical_interest_total(si, ts):
    # si = (hypCum, totalNotional, totalIbtQuantity, averageInterestRate, rebalanceTimestamp)
    base = si[1] + si[0]
    return si[0] + interest(base, si[3] * (ts - si[4]))


def soap_legs(si_pf, si_rf, ts, ibt_price):
    def pf(si):
        return ipor_division(si[2] * ibt_price, WAD) - (si[1] + hypothetical_interest_total(si, ts))

    def rf(si):
        return (si[1] + hypothetical_interest_total(si, ts)) - ipor_division(si[2] * ibt_price, WAD)

    return pf(si_pf), rf(si_rf)


# ---------------------------------------------------------------- rpc
def sel(sig):
    k = keccak.new(digest_bits=256)
    k.update(sig.encode())
    return "0x" + k.hexdigest()[:8]


def _post(payload, tries=4):
    body = json.dumps(payload).encode()
    req = urllib.request.Request(RPC, body, {"content-type": "application/json",
                                             "user-agent": "nyx-readonly/1.0"})
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                res = json.load(r)
            return res if isinstance(res, list) else [res]
        except Exception:
            if attempt == tries - 1:
                raise
            time.sleep(1.5 * (attempt + 1))


def rpc(method, params):
    res = _post({"jsonrpc": "2.0", "id": 1, "method": method, "params": params})[0]
    if "result" not in res:
        raise RuntimeError(f"{method}: {res.get('error')}")
    return res["result"]


def call(to, data, blk):
    try:
        return rpc("eth_call", [{"to": to, "data": data}, hex(blk)])
    except RuntimeError as e:
        return f"REVERT {e}"


def words(raw, n=None):
    if not isinstance(raw, str) or raw.startswith("REVERT") or raw in ("0x", ""):
        return None
    out = [int(raw[2 + 64 * i:2 + 64 * (i + 1)], 16) for i in range((len(raw) - 2) // 64)]
    return out[:n] if n else out


def block_ts(blk):
    return int(rpc("eth_getBlockByNumber", [hex(blk), False])["timestamp"], 16)


def measure(blk):
    ts = block_ts(blk)
    d = {"blk": blk, "ts": ts}
    d["book"] = words(call(STOR, "0x6c2c986e", blk), 4)
    soaps = words(call(STOR, "0xcab41820", blk), 10)
    d["si_pf"] = soaps[0:5] if soaps else None
    d["si_rf"] = soaps[5:10] if soaps else None
    d["ibt"] = words(call(ORACLE, sel("calculateAccruedIbtPrice(address,uint256)")
                          + STETH.lower()[2:].rjust(64, "0") + f"{ts:064x}", blk), 1)
    d["ibt"] = d["ibt"][0] if d["ibt"] else None
    d["glpb"] = words(call(ST_TRE, sel("getLiquidityPoolBalance()"), blk), 1)
    d["glpb"] = d["glpb"][0] if d["glpb"] else None
    d["supply"] = words(call(IPSTETH, "0x18160ddd", blk), 1)
    d["supply"] = d["supply"][0] if d["supply"] else None
    lens = words(call(ROUTER, sel("getIpTokenExchangeRate(address)") + STETH.lower()[2:].rjust(64, "0"), blk), 1)
    d["lens_rate"] = lens[0] if lens else None
    d["lens_n"] = d["supply"] * d["lens_rate"] // WAD if d["lens_rate"] and d["supply"] else None
    if d["si_pf"] and d["ibt"] is not None:
        pf, rf = soap_legs(d["si_pf"], d["si_rf"], ts, d["ibt"])
        d["soap_pf"], d["soap_rf"], d["soap"] = pf, rf, pf + rf
        d["n"] = d["glpb"] - d["soap"]
        d["rate"] = ipor_division(d["n"] * WAD, d["supply"])
    return d


def fmt_book(b):
    return "None" if b is None else "(" + ",".join(f"{w / 1e18:g}" for w in b) + ")"


def cmd_soap(blocks):
    for blk in blocks:
        d = measure(blk)
        print(f"blk {blk} ts={d['ts']} book={fmt_book(d['book'])} ibt={d['ibt']}")
        print(f"   glpb={d['glpb']} supply={d['supply']}")
        print(f"   soap_pf={d['soap_pf']} soap_rf={d['soap_rf']} soap={d['soap']}")
        print(f"   N_port={d['n']} rate_port={d['rate']}")
        if d["lens_rate"] is not None:
            print(f"   N_lens={d['lens_n']} rate_lens={d['lens_rate']} "
                  f"dN={d['n'] - d['lens_n']} dRate={d['rate'] - d['lens_rate']} "
                  f"{'MATCH' if d['rate'] == d['lens_rate'] else 'MISMATCH'}")
        else:
            print("   lens: REVERT (legacy era)")
        print()


def cmd_band(blocks):
    for blk in blocks:
        d = measure(blk)
        gap = d["soap"]
        band = "EMPTY-TIGHT" if abs(gap) <= 100 else ("LIVE-BOOK" if d["book"] != [0, 0, 0, 0] else "EMPTY-STALE!")
        ppm = -gap * 10 ** 6 // d["n"] if d["n"] else 0
        print(f"blk {blk} book={fmt_book(d['book'])} glpb={d['glpb']} soap={gap} "
              f"N={d['n']} rate={d['rate']} overclaim_ppm={ppm} {band}")


def cmd_closes(path):
    blocks = [int(x) for x in open(path).read().split() if x.strip()]
    out = open(os.environ.get("NYX_OUT", "/dev/stdout"), "a", buffering=1)
    worst = None
    stats = {"empty_after": 0, "soap_zero_after": 0, "n": 0}
    for b in blocks:
        try:
            before, after = measure(b - 1), measure(b)
        except Exception as e:  # network hiccup: record and continue
            out.write(f"{b} ERROR {e}\n")
            continue
        stats["n"] += 1
        empty_after = after["book"] == [0, 0, 0, 0]
        stats["empty_after"] += int(empty_after)
        stats["soap_zero_after"] += int(abs(after["soap"]) <= 100)
        ppm = -after["soap"] * 10 ** 6 // after["n"] if after["n"] else 0
        if worst is None or abs(ppm) > abs(worst[1]):
            worst = (b, ppm)
        out.write(f"{b} book_before={fmt_book(before['book'])} book_after={fmt_book(after['book'])} "
                  f"soap_before={before['soap']} soap_after={after['soap']} "
                  f"glpb={after['glpb']} N={after['n']} rate={after['rate']} "
                  f"ppm_after={ppm} book_emptied={int(empty_after)}\n")
    out.write(f"# closes={stats['n']} empty_book_after={stats['empty_after']} "
              f"soap_zero_after={stats['soap_zero_after']} worst_ppm={worst}\n")


def main(argv):
    if len(argv) < 3:
        print(__doc__)
        return 2
    mode = argv[1]
    if mode == "closes":
        cmd_closes(argv[2])
        return 0
    blocks = [int(x) for x in argv[2:]]
    if mode == "soap":
        cmd_soap(blocks)
    elif mode == "band":
        cmd_band(blocks)
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
