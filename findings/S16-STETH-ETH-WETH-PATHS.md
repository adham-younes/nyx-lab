# S16 — stETH pool ETH and WETH provide paths: whole-balance credit, whole-balance refund, value-equivalence (s2s)

Tick: 2026-12-25T02:0xZ · read-only (`eth_call` view reads + a local `anvil` fork; **no mainnet transaction**)
Surface: the two stETH provide input paths that had never been measured (`provideLiquidityEth`, `provideLiquidityWEth`);
the direct `provideLiquidityStEth` path was measured as the control.
Harness: `findings/harness/steth-eth-weth-paths-probe.sh`
Raw: `findings/snapshots/20261225T0145Z/steth-eth-weth.raw` (fork pin 26,704,174) ·
`findings/snapshots/20261225T0145Z/live-pin.raw` (live pin 26,704,265)
Fork pin: **block 26,704,174** on `https://ethereum-rpc.publicnode.com`, four fresh `cast wallet new` keys (M-027).

## 0. Deployed-era source (OBSERVED, Sourcify `match`, solc 0.8.26)

`AmmPoolsServiceStEth` `0xcd96BA8995E6e0146df363b80e6f1F2B93fbEbBc` (fetched this tick:
`curl -s "https://sourcify.dev/server/v2/contract/1/0xcd96…ebbc?fields=sources"`; runtimeMatch `match`).
The router delegatecalls it, so `address(this)` is the router `0x16d104009964e694761C0bf09d7Be49B7E3C26fd`:

```
provideLiquidityWEth(beneficiary, wEthAmount):        provideLiquidityEth(beneficiary, ethAmount):
  require(wEthAmount > 0)                               require(ethAmount > 0); require(msg.value > 0)
  cap check: LP + wEthAmount <= maxLiquidityPoolBalance  cap check: LP + ethAmount <= maxLiquidityPoolBalance
  WETH.safeTransferFrom(msg.sender -> ROUTER, amt)      _depositEth(ethAmount, beneficiary, LP)
  WETH.withdraw(amt)            // ETH lands in router
  _depositEth(wEthAmount, beneficiary, LP)

_depositEth(ethAmount, beneficiary, LP):
  try IStETH.submit{value: ethAmount}(address(0)) {
      uint256 stEthAmount = IStETH(stEth).balanceOf(address(this));   // <-- WHOLE router stETH balance
      if (stEthAmount > 0) {
          rate = _getExchangeRate(LP);                                // LP read BEFORE the submit
          IStETH.safeTransfer(ammTreasury, stEthAmount);              // whole balance, not the delta
          mint(beneficiary, floor(stEthAmount * 1e18 / rate));
      }
  } catch { revert StEthSubmitFailed(ethAmount, AmmErrors.STETH_SUBMIT_FAILED); }
```

Three structural facts follow, all measured below: (1) the credited amount is the router's **whole** stETH balance,
not the `submit()` delta; (2) the ETH path has **no `msg.value == ethAmount` check** and the router refunds its
**whole** ETH balance to `msg.sender` (`_returnBackRemainingEth`); (3) `submit{value: ethAmount}` can spend ETH
the caller did not send, if the router happens to hold any.

## 1. M-029 — whole-balance credit is real and reachable (OBSERVED, fork)

Snapshot taken, donor sent **1 stETH** to the router, then a fresh key provided **0.1 ETH** through the ETH path:

| measurement | value |
|---|---|
| router stETH before / after donation | 1 wei / 1,000,000,000,000,000,000 |
| ipstETH minted by the 0.1 ETH provide | **946,432,859,706,465,409** (baseline for 0.1 ETH: 86,039,350,882,405,946) |
| implied stETH credited (`mint·rate/1e18`) | **1,099,999,999,999,999,998** = 0.1 paid + 1.0 donation |
| router stETH after the call | 1 wei |

INFERRED: the whole-balance read is not dead code — a pre-stranded stETH balance is credited in full to the next
ETH/WETH provider. It is **not payable**: the balance can only be created by a transfer into the router, and no
in-scope flow leaves stETH there (measured residue below is 1 wei). Donor-funded, so this is informational.

## 2. M-030 — whole-balance refund lets a caller pay less than `ethAmount` (OBSERVED, fork)

Same snapshot, donor sent **1 ETH** to the router, then a fresh key called `provideLiquidityEth(beneficiary, 1e17)`
with **`msg.value = 1 wei`**:

| measurement | value |
|---|---|
| call result | success, gas 287,525 |
| ipstETH minted | 86,039,350,882,405,946 (full 0.1 ETH of credit) |
| caller net ETH change incl. gas | **+899,997,965,055,613,700 wei** (the caller was *paid*) |
| router ETH after | 0 |

`submit{value: 1e17}` consumed 1e17 of the donor's ETH; `_returnBackRemainingEth` then refunded the remaining
~0.9 ETH **to the caller**. Under-funded `msg.value` is therefore not rejected when the router holds ETH.

Control (no router balance), fork, fresh key: `provideLiquidityEth(b, 2e17)` with `msg.value = 1e17` →
`StEthSubmitFailed(200000000000000000 [2e17], "IPOR_338")`, router ETH 0, actor stETH 0 — **atomic revert, no
partial consumption** (the `try/catch` around `submit` wraps only the external call; nothing is written before it).

INFERRED: same class as M-017/M-024 (donor-only, not payable). What is new is that the stETH ETH path shares the
router's whole-balance ETH refund, so the "pay 1 wei, get 0.1 ETH of credit" step is reachable on this pool too.

## 3. M-031 — all three input paths mint the SAME ipTokens per unit of value (OBSERVED, fork)

Same-block control (automine off, three provides mined in **one** block, so identical `block.timestamp` and identical
`rate` — this removes the vault-fee drift of M-028 entirely):

| path | ipstETH minted | provide event `amountStEth` |
|---|---|---|
| `provideLiquidityStEth` (direct) | 86,039,350,882,405,946 | 100,000,000,000,000,000 |
| `provideLiquidityEth` | 86,039,350,882,405,946 | 100,000,000,000,000,000 |
| `provideLiquidityWEth` | 86,039,350,882,405,946 | 100,000,000,000,000,000 |

spread ETH-vs-direct = **0 wei**, WETH-vs-ETH = **0 wei**; `exchangeRate` in all three events = 1,162,258,884,736,063,776.

Sequential (different blocks, drift present) the mints were 86,039,350,270,344,053 / …371,616,362 / …682,163,577 and
the implied rates fell monotonically (1.1622588930e18 → 1.1622588815e18), i.e. the only difference between the three
paths is the elapsed-time vault fee, not the path. `msg.value` handling on the ETH path: `msg.value = 0.15 ETH` with
`ethAmount = 0.1 ETH` → sender net spend exactly **1e17** (0.05 refunded, router ETH 0); `msg.value = 0` on the WETH
path with `msg.value = 0.05` attached → sender net ETH spend **0** (the stray value is refunded), router ETH 0.

Residue after **every** call in every case: router ETH 0, WETH 0, stETH **1 wei** (the live-state dust), WETH
allowance caller→router 0.

## 4. M-032 — the 1 wei router dust is a Lido share-rounding invariant, recycled every call (OBSERVED)

Decoded logs of the same-block batch (`cast receipt … --json`, raw appended to the same file):

```
ETH path:  Submitted(1e17, 0)
           Transfer(0 -> router, 99,999,999,999,999,999)      <-- Lido mints shares, balance credited = amt-1
           TransferShares(0 -> router, 79,814,642,812,747,485)
           Transfer(router -> treasury, 100,000,000,000,000,000)   <-- requested amount in the event
           TransferShares(router -> treasury, 79,814,642,812,747,485)
           ProvideLiquidityEth(rate, amountEth=1e17, amountStEth=1e17, ipTokens=86,039,350,278,811,232)
```

`submit(1e17)` credits `1e17 − 1` wei (shares floor), the pre-existing 1 wei dust tops the router back up to exactly
`1e17`, so the whole-balance credit is exactly the value paid; the transfer to the treasury then floors shares again
and **re-creates** the 1 wei in the router. `balanceOf` therefore reads 1 wei before and after every provide — the
dust is recycled, never accumulates and never grows. Informational (S15 already bounded the ≤1 wei per provide loss).

## 5. M-033 — a WETH donation to the router is permanently stranded (OBSERVED, informational)

1 WETH donated to the router, then a normal `provideLiquidityWEth(0.1)` from a fresh key: router WETH stays
**1,000,000,000,000,000,000** (the service withdraws exactly `wEthAmount`, not the whole balance) and no refund path
exists for WETH (`_returnBackRemainingEth` handles ETH only). Donor-only and no in-scope flow strands WETH, so
informational, not a finding.

## 6. M-034 — METHOD CORRECTION to M-028: the AM vault fee is **per second**, not per block (OBSERVED)

Controlled timestamps on a fork (`evm_setNextBlockTimestamp` + `evm_mine`):

| step | AM.maxWithdraw(treasury) | delta | wei/s |
|---|---|---|---|
| t0 (block 26,704,273) | 31,380,939,004,167,225,688 | — | — |
| t0 + 1 s | 31,380,939,001,181,961,856 | −2,985,263,832 | −2,985,263,832.0 |
| t0 + 60 s | 31,380,938,822,066,131,935 | −179,115,829,921 | −2,985,263,832.02 |
| t0 + 3,600 s | 31,380,928,075,116,336,726 | −10,746,949,795,209 | −2,985,263,832.00 |

The fee is exactly linear in **time** (−2,985,263,832 wei/s at the current AM size, ≈ −9.5e-11 relative/s ≈ 0.3 %/yr).
M-028's "−2,985,263,832 wei per block" was per **1-second anvil block**; on mainnet's 12 s blocks the same drift is
≈ −3.58e10 wei/block. Live confirmation: LP fell 30.334794409661979206 → 30.334791045269640539
(−3,364,392,338,667 wei) between blocks 26,704,174 and 26,704,265 (91 blocks ≈ 1,092 s → 3.08e6 wei/s of LP, the LP
leg is smaller than the AM leg). Binding: quote the drift **per second**, and never compare wei deltas from blocks
with different timestamps without it.

## 7. Fresh pin (OBSERVED, live, block 26,704,265)

`ipstETH supply 26,099,860,015,917,816,652` · `LP 30,334,791,045,269,640,539` · `rate 1,162,258,764,099,463,316`
· `treasury stETH 25,622,013,893,001,175` · `AM.maxWithdraw(treasury) 31,380,939,290,752,553,560` ·
`assets 31,406,561,304,645,554,735` · full-exit coverage **1.035331388×** · router stETH **1 wei**, router ETH **0**.
No drift versus M-026/M-028 beyond the per-second vault fee: supply is unchanged since the earlier pins, so all LP
movement is the AM leg's fee.

## 8. Verdict

**No finding; class CLOSED.** The stETH ETH/WETH provide paths are value-conservative to the wei:

- all three input paths mint the same ipstETH for the same value in the same block (spread 0);
- `msg.value` over-send and stray `msg.value` on the non-ETH path are refunded to `msg.sender`; under-funding reverts
  atomically with `StEthSubmitFailed(2e17, IPOR_338)`;
- the whole-balance credit (M-029) and whole-balance refund (M-030) are real but require a **donor** to strand
  stETH/ETH on the router; no in-scope flow strands either (residue is 1 wei of recycled Lido dust), and a donated
  WETH balance has no sweep path at all (M-033);
- every wei-level residual is bounded by, and directionally consistent with, the out-of-scope AM vault's
  **−2,985,263,832 wei/s** fee (M-034).
