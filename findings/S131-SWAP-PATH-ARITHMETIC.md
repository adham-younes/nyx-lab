# S131 — C-104 SWAP-PATH ARITHMETIC: the caveat S130 left open is closed — the swap/close-swap code has no unchecked value arithmetic and no pre-0.8 pragma (M-464..M-466)

tick s104 · 2026-12-31T05:0xZ (sandbox clock) · post-window **READ-ONLY** · head 26,748,059 ·
no transaction, no fork, no gate call · local Sourcify sources + eth_call only

raw
- `findings/snapshots/s104-20261231T0503Z/swap-path-census.txt` — full census, per-file header + every block
- `findings/snapshots/s104-20261231T0503Z/swap-pragmas.txt` — pragma of all 13 swap-path sources
- `findings/snapshots/s104-20261231T0503Z/swap-assembly.txt` — every `assembly` block in the flattened open-swap service, with arithmetic-opcode flag
- `findings/snapshots/s104-20261231T0503Z/safedecreaseallowance.txt`, `close-swap-loops.txt` — the guard and the loop headers, printed from source
- `findings/snapshots/s104-20261231T0503Z/{prereg-check,freeze-check,authority-probe,param-watch,fee-update-watch,fee-edge-threshold,fee-edge-four-pool,lido-oracle-clock}.txt`
- `findings/snapshots/watch-s104-20261231T0503Z/watch.txt`

## 0. Why this measurement existed

S130 ended with an explicit scope caveat: the unchecked/assembly census covered the **code of the
12 in-scope contracts**, and the *swap and close-swap services* "are not among the 12" — they were
cited as covered by S12/S23/S106, neither of which is an arithmetic census. The swap path is the
one place in this protocol where **collateral, notional and SOAP** are added and subtracted, and it
is reachable through the in-scope router (`0xcc735caf…`), so the caveat was the last standing gap
under C-103.

Class named here: **C-104 (arithmetic escape on the swap path)** — three ways to leave checked
arithmetic on Solidity ≥ 0.8: an `unchecked { }` block, raw assembly arithmetic, or a source
compiled under a **pre-0.8 pragma**. S130 measured the first two on the 12; this tick measures all
three on the swap path.

## 1. OBSERVED (M-464) — 46 unchecked blocks in 15 unique swap-path sources; 2 are protocol loop counters, 44 are library internals

```bash
FILES=$(find findings/snapshots -name 'AmmOpenSwapService*.sol' -o -name 'AmmCloseSwapService*.sol' \
  -o -name 'SwapLogicBaseV1.sol' -o -name 'SwapCloseLogicLib*.sol' -o -name 'AmmSwapsLens*.sol' \
  -o -name 'SpreadCloseSwapService*.sol' -o -name 'AmmCloseSwapServicePoolConfigurationLib.sol' | sort)
python3 findings/harness/unchecked-arithmetic-census.py $FILES
```

21 paths → **15 unique files** (dedup by content; the USDC/USDT/stETH deployments share sources).
`# SUMMARY unchecked_blocks=46 value_touching=0 files=15`.

| source (sha256[:12]) | unchecked | assembly |
|---|---|---|
| AmmOpenSwapService `a564435672f6` (flattened, `match`) | 44 | 11 |
| AmmCloseSwapServiceStable `c28bdc035ea6` | 1 | 0 |
| AmmCloseSwapServiceBaseV1 `6741752aeb69` | 1 | 0 |
| AmmOpenSwapServiceBaseV1 `ec608aa6b9cd` | 0 | 0 |
| AmmOpenSwapServiceStEth `9a9528190d08` | 0 | 0 |
| AmmCloseSwapServiceBaseV2 `62019d8a898d` | 0 | 0 |
| AmmCloseSwapServiceStEthBaseV2 `1ccd1c0a8f86` | 0 | 0 |
| AmmCloseSwapServiceUsdc `cce07f3a5b88` / Usdt `e3649384e856` | 0 | 0 |
| AmmCloseSwapServicePoolConfigurationLib `ba9bb168b1ca` | 0 | 0 |
| **SwapLogicBaseV1** `c420a6ddae24` / `17f0f958d044` | **0** | **0** |
| **SwapCloseLogicLib** `232bbf9ae33f` / **BaseV1** `3739a000fa9d` / `c8d59959a78e` | **0** | **0** |

The two protocol-authored blocks are the same construct in the same function, and both terminate
by construction (`findings/snapshots/s104-20261231T0503Z/close-swap-loops.txt`):

```
AmmCloseSwapServiceStable.sol:364   for (uint256 i; i != swapIdsLength; ) {
AmmCloseSwapServiceStable.sol:397       unchecked { ++i; }
AmmCloseSwapServiceBaseV1.sol:342   unchecked { ++i; }
```

`i` starts at 0, steps by exactly 1, and the condition is `!=` against the array length, so the
counter cannot pass its bound. The remaining 44 blocks are OpenZeppelin/ABDK internals bundled into
the flattened open-swap service: `SafeERC20` (`safeIncreaseAllowance`, `safeDecreaseAllowance`,
`forceApprove`), `ABDKMath64x64` (`divisionInt`, `fromInt`, `toInt`, `fromUInt`, `toUInt`,
`from128x128`, `to128x128`, `from64x64`, `to64x64`, `fromOctuple`, `toOctuple`, `fromDouble`,
`toDouble`, `isNaN`, `isInfinity`, `sign`, `cmp`, `eq`, `add`, `sub`, `mul`, `div`, `neg`, `abs`,
`sqrt`, `log_2`, `ln`, `pow_2`, `exp`, `mostSignificantBit`), `Math` (`mulDiv`, `sqrt`, `log2`,
`log10`, `log256`), `SignedMath.abs`, `Strings.toString`/`toHexString`.

**Crucially, the two files that actually compute swap economics — `SwapLogicBaseV1.sol` and
`SwapCloseLogicLib( BaseV1).sol` — contain zero `unchecked` blocks and zero assembly.** Every
collateral/notional/SOAP/spread operation there is compiler-checked.

## 2. OBSERVED (M-465) — exactly one unchecked value subtraction exists on this path, and it carries its own `require`; the harness flag missed it (false negative)

`findings/snapshots/20261225T0422Z/src/0x4EF45ECc…/AmmOpenSwapService.sol:681-687`:

```solidity
function safeDecreaseAllowance(IERC20Upgradeable token, address spender, uint256 value) internal {
    unchecked {
        uint256 oldAllowance = token.allowance(address(this), spender);
        require(oldAllowance >= value, "SafeERC20: decreased allowance below zero");
        _callOptionalReturn(token, abi.encodeWithSelector(token.approve.selector, spender, oldAllowance - value));
    }
}
```

That is the canonical OpenZeppelin guarded pattern: the subtraction sits one line below the
`require` that makes it safe. It is the only value subtraction outside checked arithmetic anywhere
on the swap path, and it is an **allowance**, not a balance, share, collateral or bucket.

Method correction (extends rule 125): `unchecked-arithmetic-census.py`'s value classifier is a
**name denylist** (`liquidityPool|totalLiquidity|balance|shares|amount|fee|notional|collateral|
supply|totalAssets|wad|…`) and it does **not** contain `allowance` or `value`, so this block was
printed with `V='.'` — the flag is a **lower bound on the risk, never the measurement**. The
measurement is the block-by-block read with the enclosing function and the preceding `require`,
which is why the harness prints every block and not just the count.

## 3. OBSERVED (M-466) — no swap-path source is compiled under a pre-0.8 pragma; the third escape route is absent

```
AmmCloseSwapServiceBaseV1/BaseV2/Stable/Usdc/Usdt/StEthBaseV2/PoolConfigurationLib  pragma solidity 0.8.26
AmmOpenSwapServiceBaseV1 / AmmOpenSwapServiceStEth / SwapLogicBaseV1 / SwapCloseLogicLib / BaseV1  0.8.26
AmmOpenSwapService.sol (flattened, 0x4EF45E)                                        pragma solidity 0.8.20
```

13/13 sources are ≥ 0.8.20, so arithmetic overflow/underflow reverts by default on this entire
path. Assembly census on the same path (`swap-assembly.txt`): **11 blocks, 10 containing an
arithmetic opcode**, and every one is a library internal — revert bubbling ×2
(`revert(add(32, returndata), …)`), `ABDKMath64x64.pow_2`'s `switch/mod` ladder, `Math.mulDiv` ×3
(the 512-bit `mulmod`/`sub` sequence), `Strings.toString` (`add(buffer, …)`, `mstore8`),
`ECDSA.tryRecover` (`mload(add(signature, …))`), `toEthSignedMessageHash`, `toTypedDataHash`.
No protocol-authored assembly exists in the swap services at all (0/0 in all 12 non-flattened files).

Provenance (OBSERVED, Sourcify v2, 2026-12-31): `0x4EF45ECcc64E4Bb36b9C46B9AD353855A48016d1`
→ `match: match` (runtime), `0x11a02a63E9142ED929B9Fd95357762Fc7bab56F9` → `exact_match`
(runtime + creation). The census is therefore about **deployed** code, not a repo checkout.

## 4. INFERRED / HYPOTHESIS

- INFERRED: with M-464..M-466 the S130 scope caveat is closed — across the 12 in-scope contracts
  **and** the swap/close-swap path they reach, no protocol-authored arithmetic on a value quantity
  escapes checked arithmetic; the only escapes are loop counters, float/`mulDiv` library internals
  and one OZ allowance subtraction with its `require` on the line above.
- INFERRED: this does **not** prove the swap economics are correct — it removes one failure mode
  (silent wrap-around) from the swap path. S23/S28 remain the economic findings of record.
- HYPOTHESIS (falsifier for a future tick): if any swap-service implementation slot changes,
  re-running the census on the new Sourcify sources either reproduces `46 / 15 files` with the same
  two loop counters, or it names a protocol-authored unchecked value block — the latter is a
  finding, not a watch item.

**VERDICT: `NO_UNCHECKED_VALUE_ARITHMETIC_ON_SWAP_PATH` (C-104 closed) — NOT PAYABLE; S28 stands.**

## 5. Alarm set + falsifiers at this tick (all executed, rule 102)

- `WATCH 0x198249a | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0
  emerg_not_owner=0`; `pause rc=0` first try (76 rows / 76 AGREE / **24 paused / 52 not-paused**);
  `WIRING GREEN`; coverage stETH **1.035286x**, weETH **1.000000x**, USDC **1.007650x**,
  USDT **1.052683x**; legacy surplus **708.639481** USDC / **898.585890** USDT — byte-identical to
  s99..s103.
- `PARAM 0x198249a | keys=75 drift=0 new=0`.
- fee **11,011,733,042,269,290** (**16th** identical read) with `idle` bit-identical; bound
  `2,250,755,676,068,630,790` ⇒ no re-bisect; `f* = 929,154,948,902,034,518` wad (**92.915495 %**)
  vs live **1.101173 %** = **91.814322 pp** below (the move vs s103 is entirely the `mw` term).
- per-lane at pin **26,748,058** — modes identical to s99..s103: stETH liquidity-bound
  `X_obs 2,250,755,676,068,630,790` residual 0, next step `BALANCE_EXCEEDED`, implied fee global+1
  wei; **USDC mw-payable 90,586,421,096** (idle 11,268,535,883 < mw ⇒ the binding constraint moved
  from idle to `mw` on this lane, same mode label as before); **USDT mw-payable 17,203,974,279**
  (idle 11,111,648,450); weETH 0/0/0.
- **Both armed falsifiers `FLAT_CONSISTENT`** (17th flat read): shares
  `1,775,983,051,750,197,739`, `idle` `2,225,970,955,420,390,693`, rate `1.253373985312944416`,
  fee `11,011,733,042,269,290` bit-identical to the frozen `pre_pin` 26,746,657, identity residual
  **0**, model delta **0**, **zero** `TokenRebased` in either window; freeze buckets bit-identical,
  identity residual 0; neither prereg re-recorded (rule 98). The event is due
  **2026-12-31T12:21:47Z..12:23:11Z**; at head 26,748,053 the frozen window
  `[26,750,228, 26,750,277]` is **2,175..2,224 blocks** away, unreachable this tick.
- **Authority probe (due s104) — unchanged**, `block=26,748,053`, manager
  `0xad88f84c152f9a65f71472235f9e8f3f63abee79`: code 8,872 B, three EIP-1967 slots empty, slots
  0..47 all zero, `authority()` `0xa3281cd6…7238`, role **902** / admin **100** / guardian **2** /
  `getTargetAdminDelay` **0**, `canCall` + `hasRole` `[1,0]` for the setter EOA `0x6d3b…e6e6`
  **only** (`[0,0]` for manager EOA `0xb7be…3459`, router, poolsTreasury, stETH AmmTreasury, stETH
  AM vault, CONTROL EOA, zero address); `hasRole(100, …)` = `[0,0]` for all eight probed accounts;
  **9 of 28** `PUSH4` constants are role-gated (901/100/100/3/5/3/902/5/200) ⇒ **no membership
  change, crawler not run** (rule 84).
- **Second clock MEASURED on completion** (`timeout 400`, rc=0, 45 lines + `#JSON` summary,
  `lido-oracle-clock.txt`, head 26,748,082): **30 events / 29 intervals**, `d_report_ts` set
  **{86400}** (exact), `timeElapsed` set {86400}, `report_ts` time-of-day **`12:00:11Z` on 30/30**,
  block latency band **[1296, 1380] s** (spread 84), block time over span **12.05450 s/block**;
  next `report_ts` **1798718411 = 2026-12-31T12:00:11Z**; oracle block window
  **[26,750,253, 26,750,261]** sits **inside** the frozen `DUE_WINDOW [26,750,228, 26,750,277]`
  (**overlap YES**), **2,146..2,195 blocks** from head. Byte-for-byte the same summary as
  s101..s103 — the two clocks still agree, so the wall-clock due window stands. Note the
  measurement discipline: the first attempt at this command hit the terminal's soft timeout with
  only the header line written and its output file empty; a first draft of this section called that
  UNMEASURED and would have been wrong — **the run was still alive** (`ps` showed pid alive at
  3:14 elapsed) and completed on the bounded retry. An empty file is UNMEASURED *at the moment it is
  read*; check for a live process before writing the verdict (rule 102 corollary).
