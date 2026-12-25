# S22 — legacy-route reconcile: M-060 was a calldata bug (M-062..M-065) — 2026-12-25

Scope: in-scope router `0x16d104009964e694761C0bf09d7Be49B7E3C26fd` and the legacy pools
service `0x912AE5D95BD86F4aE6E580a0fA14A124C998f337` it delegatecalls.
Read-only: `eth_getCode`, `eth_getStorageAt`, `eth_call`, `debug_traceCall` (callTracer).
**No transaction, no fork, no mainnet write.** RPC `https://eth.drpc.org`.

Harness: `findings/harness/legacy-route-reconcile.py`, `findings/harness/legacy-route-controls.py`
Raw: `findings/snapshots/20261225T0405Z/legacy-route-reconcile.json`

Pins: 26,703,288 (S6) · 26,703,979 (S17) · 26,704,174 (M-028) · 26,704,799 (S21) · head 26,704,874.

---

## M-062 — the 249-gas empty revert is the ABI decoder, not a protocol guard (OBSERVED)

Same selector, same caller, same block, two calldata lengths:

| calldata | length | result at ALL FOUR pins |
|---|---|---|
| `e8bd543f` + 64-hex address word + 64-hex amount | 68 B | `IPOR_304` (`0x08c379a0…49504f525f333034`) |
| `e8bd543f` + **32-hex** address word + 64-hex amount | 52 B | `Address: low-level delegate call failed` |

callTracer on the 52-byte case (pin 26,703,288, identical at the other three):

```
CALL        router  gasUsed 0xa522  (42,274)
 DELEGATECALL 0xcc735caf…61d6  gasUsed 0x3e85  (16,005)
  DELEGATECALL 0x912ae5d9…f337  gasUsed 0xf9   (249)  output 0x
```

249 gas is below one cold `SLOAD`; the frame produces no output. That is Solidity's ABI
decoder rejecting short calldata (`revert(0,0)`), i.e. exactly the harness bug S21's own
METHOD note (b) described but whose constant (`"0"*24 + "deadbeef"`) was still in the probe.

**M-059/M-060 CLOSED.** S6's `IPOR_304` and S17's full drain were both correct measurements;
nothing changed on chain. **M-061 (permanent freeze of ~$108k) is REFUTED.**

Infrastructure was identical at every pin, so no upgrade can explain anything here:
router EIP-1967 impl `0xcc735caf5354415308dbd826e9734a70b69461d6` at all four pins,
impl code 20,090 B, service code 21,057 B, all four legacy selectors
(`e8bd543f` `d800fe8f` `4e854bd9` `54653e97`) present in both.

## M-063 — the deposit argument is ASSET units; the real ceiling is 499,908,642.03 USDC (OBSERVED)

The correct-calldata trace reaches the cap check:

```
service  → storage.getBalance        0x12065fe0
         → AM.maxWithdraw(treasury)  0xce96cb77
         → storage.getExtendedBalance 0xcab41820
         → oracle.calculateAccruedIbtPrice 0x0e5c7129
         → ipUSDC.totalSupply        0x18160ddd
         → storage 0x89d39b40 (addLiquidityInternal) args:
              beneficiary, amount = 1e30, cfgMax = 5e26  → IPOR_304
```

`1e18` input became `1e30` on the storage call: **×1e12**. Source confirms it —
`AmmPoolsService.sol:230` `wadAssetAmount = IporMath.convertToWad(assetAmount, poolCfg.decimals)`
then `:232` `addLiquidityInternal(beneficiary, wadAssetAmount, uint256(max)*1e18)`.

Boundary bisected to the unit at pin 26,704,799:

| input (asset units) | result |
|---|---|
| 499,908,642,028,424 | `ERC20: transfer amount exceeds allowance` (cap passed) |
| 499,908,642,028,425 | `IPOR_304` |
| 500,000,000,000,000 | `IPOR_304` |
| 1,000,000 (1 USDC) | `ERC20: transfer amount exceeds allowance` |

Cap − LP = `5e26 − 91,357.971575726726×1e18 = 4.9990864202842425e26` wad = 499,908,642,028,424.25
asset units ⇒ the measured floor matches to the unit.

So: deposits are **open**, with ~499.9 M USDC / ~499.98 M USDT of headroom (M-055/M-058
confirmed). S6/M-012's numbers were right but its unit label was wrong: the ceiling
≈4.999e14 is **asset units (499,908,642.03 USDC)**, not "0.0005 token". S4's `IPOR_304` came
from passing `1000e18` = 1e21 asset units = 1e15 USDC.

## M-064 — the legacy redeem route is alive (OBSERVED)

`redeemFromAmmPoolUsdc/Usdt(CALLER, 1e6)` from an EOA holding zero ipToken returns a
data-bearing `IPOR_403` at pins 26,703,288 **and** 26,704,799 (never the 249-gas empty revert).
The exit path is reachable; no frozen capital. (S17 already executed 92 real redemptions.)

## M-065 — deposit-path liveness controls (OBSERVED, benign)

- USDC, 1e6 asset units: cap passes, stops at `USDC.transferFrom` →
  `ERC20: transfer amount exceeds allowance` (176,678 gas). Correct: the probe EOA has no
  balance/allowance.
- USDT, 1e6 asset units: cap passes, stops at `USDT.transferFrom` → `INVALID` opcode (old
  `TetherToken` uses `assert`, hence no revert data) surfaced as
  `SafeERC20: low-level call failed`. Token behaviour, not protocol behaviour.

---

## Verdict

No finding. This tick removed a false anomaly and corrected one unit label; it added no
attack surface and no payable claim. The legacy deposit/redeem routes are alive and the pools
are far from their caps.

## Method notes (binding for later ticks)

- A revert with **empty data and <300 gas inside a service frame** is the ABI decoder, not a
  guard. Compare against the same selector with a well-formed 68-byte calldata before
  reporting an anomaly. (This cost S21 a full tick.)
- `eth.drpc.org` returns **HTTP 403 to python-urllib**; send `user-agent: curl/8.5.0` (or use
  curl). `pycryptodome` is absent in a fresh sandbox (`pip install pycryptodome`) — compute
  selectors once and hard-code them in the probe.
- Read the amount/limits in the **calldata of the deepest frame**, not from the source's
  variable names: here the source calls the input `assetAmount`, and only the trace (1e18 →
  1e30) plus the unit-exact boundary proved the ×1e12 conversion.

## Next unit of work (queued, one tick)

`s2z_swap_signature_binding` — the last reachable surface not yet reviewed: the stETH/USDC/USDT
open-swap path is gated by an operator-issued EIP-712 signature checked against
`messageSigner` (M-052/M-053). Static review of the deployed
`AmmOpenSwapService` / `AmmOpenSwapServiceStEth` verification: (a) the exact struct and
`DOMAIN_SEPARATOR` (chainId, verifyingContract, name/version), (b) whether every economic field
(payer, beneficiary, collateral, notional, direction, deadline, **asset/pool**) is inside the
signed digest, (c) deadline/nonce handling and cross-pool or cross-asset replay, (d) whether a
captured signature can be re-submitted by a third party with a different `msg.sender` for
profit. A field outside the digest is a payable candidate; expect none.
