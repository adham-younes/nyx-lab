# S11 — IpToken static review + treasury write-surface sweep (M-018, M-019)

Tick: 2026-12-25T00:0xZ (real grant expiry 2026-12-25T04:45Z still in the future ⇒ execution window open,
but every action this tick was read-only: Sourcify fetch + `eth_call` + offline source review).
RPC: `https://ethereum-rpc.publicnode.com`. Pin block **26,703,719** where a pin is stated.
No mainnet transaction was sent.

## 0. Method unlock (important for later ticks)

S1 said "repo HEAD does not reproduce deployed bytecode ⇒ pinned historical build required". That blocker is
now **removed for all 11 in-scope addresses**: Sourcify holds verified sources whose *runtime* bytecode matches
the deployed code, so the deployed-era source is available without reconstructing the 2023/2024 build.

| in-scope address | role | impl / build | solc | Sourcify `match` / `runtimeMatch` |
|---|---|---|---|---|
| 0x16d104009964e694761C0bf09d7Be49B7E3C26fd | router proxy | impl 0xcc735caf5354415308dbd826e9734a70b69461d6 | 0.8.26 | match / match |
| 0x63395EDAF74a80aa1155dB7Cd9BBA976a88DeE4E | treasury stETH | impl 0x30Ae182cC30D312Dd4f2824C635B8dc5f805153c | 0.8.26 | match / match |
| 0xcC2fF2D38666723ea56c122097F6215B90d74196 | treasury weETH | impl 0xb1C0cCB170F0Af6ec8Ad6a8622D0136fB744f0c0 | 0.8.26 | match / match |
| 0x137000352B4ed784e8fa8815d225c713AB2e7Dc9 | treasury USDC | impl 0x866d6c951c4b29120e5a545440280ad8d4a0eb49 | 0.8.26 | exact_match / exact_match |
| 0x28BC58e600eF718B9E97d294098abecb8c96b687 | treasury USDT | impl 0xabcb3ad4f5ec4f662c4e253916d952244049a82b | 0.8.26 | exact_match / exact_match |
| 0xB3d1c1aB4D30800162da40eb18B3024154924ba5 | storage USDC | impl 0x91c35e8edc103468692d2394b48b0b3d228f6ab1 | 0.8.26 | match / match |
| 0x364f116352EB95033D73822bA81257B8c1f5B1CE | storage USDT | impl 0x622827f76a106aa9f4399d8e2f5ff9822a593f2e | 0.8.26 | match / match |
| 0x77Fe3a8E8d1d73Df54Ca07674Bf1bD6C5841e3b5 | storage weETH | impl 0x4f4f1613e9bb13e874d1d066dfeb2aacfe84ef8c | 0.8.20 | match / match |
| 0x7c0e72f431FD69560D951e4C04A4de3657621a88 | ipUSDC | IpTokenUsdt.sol | 0.8.15 | match / match |
| 0xc40431b6C510AeB45Fbb5e21E40D49F12b0c1F0c | ipstETH | IpToken.sol | 0.8.20 | match / match |
| 0xaC5B04988BC71bEE96f8D93040777Db3ef166125 | ipweETH | IpToken.sol | 0.8.20 | match / match |

Fetch pattern (repeatable):

```bash
curl -s "https://sourcify.dev/server/v2/contract/1/<address>?fields=sources,compilation" -o out.json
python3 -c "import json;d=json.load(open('out.json'));print(d['match'],d['runtimeMatch'],d['compilation']['compilerVersion'])"
```

## 1. IpToken static review (three non-upgradeable in-scope tokens)

### 1.1 Deployed source (OBSERVED)

- `ipstETH` / `ipweETH` (solc 0.8.20): `contract IpToken is IporOwnable, IIpToken, ERC20`, OZ ERC20 v4.9
  (unmodified `_transfer/_mint/_burn/_spendAllowance`), **no** `_beforeTokenTransfer` override, **no** EIP-2612
  `permit`, no hooks, no delegate/voting extensions.
  `mint(account,amount)` / `burn(account,amount)` are `onlyTokenManager`, `amount > 0` required (`IPOR_400` /
  `IPOR_401`). `setTokenManager` is `onlyOwner`. `decimals()` is the immutable 18 (NOT the asset decimals).
- `ipUSDC` (solc 0.8.15, file `IpTokenUsdt.sol`): same shape but the manager is `_joseph` with
  `onlyJoseph` → `MiltonErrors.CALLER_NOT_JOSEPH` = **`IPOR_327`** (not `IPOR_323`), and the setter is
  `setJoseph` (`onlyOwner`).
- Storage layout (verified against slot reads): `0 _owner`, `1 _appointedOwner`, `2 _balances`,
  `3 _allowances`, `4 _totalSupply`, `5 _name`, `6 _symbol`, `7 manager`.

### 1.2 Measured state (OBSERVED)

| token | owner | asset | manager (getter + slot 7) | totalSupply |
|---|---|---|---|---|
| ipUSDC | 0xD92E9F039E4189c342b4067CC61f5d063960D248 | USDC 0xA0b8…eB48 | **router 0x16d1…26fd** (slot 7) | 70196480103912275467038 |
| ipstETH | 0xD92E9F039E4189c342b4067CC61f5d063960D248 | stETH 0xae7a…fE84 | **router 0x16d1…26fd** | 26099860015917816652 |
| ipweETH | 0xD92E9F039E4189c342b4067CC61f5d063960D248 | weETH 0xCd5f…b7ee | **router 0x16d1…26fd** | 438684912160995870 |

`getTokenManager()` exists on the 0.8.20 build; the legacy ipUSDC has no getter (`poolsService()`,
`getTokenManager()`, `getJoseph()` all revert empty), so slot 7 was read directly.

The manager being the **router** (not the pools service) is expected: the pools-service implementations are
`delegatecall`ed by the router, so `msg.sender` of `ipToken.mint` is the router.

### 1.3 Gating measurements (OBSERVED, `eth_call`, sender `0x…DeaDBeef`)

```bash
ATK=0x00000000000000000000000000000000DeaDBeef
cast call 0x16d104009964e694761C0bf09d7Be49B7E3C26fd "mint(address,uint256)" $ATK 1000000000000000000 --from $ATK
cast call 0x16d104009964e694761C0bf09d7Be49B7E3C26fd "burn(address,uint256)" $ATK 1000000000000000000 --from $ATK
cast call 0xc40431b6C510AeB45Fbb5e21E40D49F12b0c1F0c "mint(address,uint256)" $ATK 1000000000000000000 --from $ATK
cast call 0x7c0e72f431FD69560D951e4C04A4de3657621a88 "burn(address,uint256)" $ATK 1 --from $ATK
```

| call | result |
|---|---|
| `router.mint(...)` | revert **IPOR_012** (ROUTER_INVALID_SIGNATURE) |
| `router.burn(...)` | revert **IPOR_012** |
| `ipstETH.mint/burn` direct | revert **IPOR_323** (CALLER_NOT_TOKEN_MANAGER) |
| `ipweETH.mint/burn` direct | revert **IPOR_323** |
| `ipUSDC.mint/burn` direct | revert **IPOR_327** (CALLER_NOT_JOSEPH) |

`mint`/`burn` selectors are absent from the router's routing table (`IporProtocolRouterEthereum._getRouterImplementation`),
so the manager role cannot be borrowed through the router's fallback or `batchExecutor`.

### 1.4 Routing-table selector collision census (OBSERVED, offline)

Parsed every `<Interface>.<fn>.selector` reference in the exact-match router source (110 references), resolved
each to a signature from the same verified source set, and computed the 4-byte selector:

- 110 references → 110 distinct signatures → **110 distinct selectors, 0 collisions**.
- No public selector coincides with an owner-gated one (`setMessageSigner`, `setAmmPoolsParams`,
  `depositToAssetManagement`, `emergencyCloseSwaps*`, …), so the `if/else if` ordering of the routing table is
  not exploitable by a crafted 4-byte collision.

Raw: `findings/snapshots/20261225T0015Z/router-selectors.tsv` (selector, interface, signature).

## 2. Treasury write-surface sweep (in-scope `AmmTreasuryEthProxy` + `AmmTreasuryWeEthProxy`)

Full ABI of the BaseV2 treasury (impl `getVersion()` = **2003**), every non-view function called from an
unprivileged EOA with dummy arguments (read-only `eth_call`, so nothing can be written):

| function | stETH treasury 0x6339… | weETH treasury 0xcC2f… |
|---|---|---|
| addPauseGuardians(address[]) | Ownable: caller is not the owner | same |
| removePauseGuardians(address[]) | Ownable | same |
| transferOwnership(address) | Ownable | same |
| renounceOwnership() | Ownable | same |
| confirmTransferOwnership() | **IPOR_007** (SENDER_NOT_APPOINTED_OWNER) | same |
| unpause() | Ownable | same |
| upgradeTo(address) | Ownable | same |
| pause() | `0x52b449f3` = CallerNotPauseGuardian(IPOR_011, 0xdeadbeef) | same |
| initialize(bool) | Initializable: already initialized | same |
| depositToAssetManagementInternal(uint256) | **IPOR_008** (CALLER_NOT_IPOR_PROTOCOL_ROUTER) | same |
| withdrawFromAssetManagementInternal(uint256) | **IPOR_008** | same |
| withdrawAllFromAssetManagementInternal() | **IPOR_008** | same |

**12/12 denied on both treasuries. No unguarded write path.** (Extends M-009 from the proxies to the
treasury implementation surface itself.)

Wiring (OBSERVED, pin 26,703,719):

| | stETH treasury | weETH treasury |
|---|---|---|
| router() | 0x16d1…26fd (in scope) | 0x16d1…26fd |
| asset() | stETH 0xae7a…fE84 | weETH 0xCd5f…b7ee |
| ammStorage() | 0x08a8Ec037DF2e54194B397cd7c761631440197c6 (out of scope) | **0x77Fe3a8E8d1d73Df54Ca07674Bf1bD6C5841e3b5 (in scope)** |
| ammAssetManagement() | 0xB8a451107A9f87FDe481D4D686247D6e43Ed715e | 0x087b40429637F5366175b1C9379613b01d00a860 |
| paused() | false | false |

## 3. Freeze mechanism — reachability now answered (M-019)

`AmmTreasuryBaseV2.getLiquidityPoolBalance()` (exact-match source) is

```
LP = convertToWad(asset.balanceOf(treasury)) + convertToWad(AM.maxWithdraw(treasury))
     - collatPF - collatRF - iporPublicationFee - treasuryBucket - liquidationDeposit
```

and `.toUint256()` reverts if that sum is negative. Measured decomposition at pin 26,703,719 (OBSERVED, exact to the wei):

```
assets  = 0.025622013893001175 (treasury stETH) + 31.380959100963342730 (AM maxWithdraw) = 31.406581114856343905
buckets = pubFee 0.360000000000000000 + treasury 0.711770259375914196 + collatPF 0 + collatRF 0 + liqDep 0
        = 1.071770259375914196
LP      = 30.334810855480429709   ==  getLiquidityPoolBalance()  (exact)
lens rate router.getIpTokenExchangeRate(stETH) = 1.162259523115441834 == LP / ipstETH supply (soap = 0)
```

weETH at the same pin: treasury weETH 486320372188819783, AM maxWithdraw 0, all buckets 0 ⇒
`getLiquidityPoolBalance()` = 486320372188819783 (exact; consistent with the earlier pin).

Reproduced from clean state by `findings/harness/iptoken-treasury-probe.sh` at pin 26,703,723:

```
LP       30334810712187765773
assets   25622013893001175 + 31380958957670678794 = 31406581071563679969
buckets  360000000000000000 + 711770259375914196   = 1071770259375914196
assets - buckets                                  = 30334810812187765773  == LP
```

(absolute values move a few 1e-9 stETH per block with the vault's share price; the identity is exact at every pin).

Reachability of a negative LP (i.e. a freeze of provide/redeem):

- The subtracted terms (`collatPF`, `collatRF`, `iporPublicationFee`, `liquidationDeposit`) can only be raised
  by `openSwap`, which requires an EIP-712 `RiskIndicatorsInput` from the off-chain `messageSigner`
  (`setMessageSigner` is owner-gated — M-009). `treasuryBucket` moves only via owner `transferToTreasury`.
- The added terms can only be *lowered* by redeem/treasury payout (each bounded by LP itself, so LP stays ≥ 0),
  or by an AM (out-of-scope ERC-4626 vault) loss. An unprivileged actor can only *increase* assets by donating.
- Freeze would need assets < 1.0718 stETH, i.e. a ~96.6% loss of the 31.4 stETH treasury position.

**Verdict: the `toUint256` freeze is real in code but NOT reachable by an unprivileged actor. M-005/M-019
CLOSED — the mechanism exists, the trigger is an out-of-scope vault catastrophe or a signer-gated swap, not an
attacker action.** (INFERRED from exact-match source + the measured term decomposition; no attacker lever to
test on a fork exists.)

## 4. Verdict

- **IpToken class CLOSED as no-finding (M-018).** Stock OZ ERC20, no permit/hooks, manager = router,
  mint/burn denied to every caller except the router-delegatecalled pools service; the router's 110-entry
  routing table has no collision and does not expose `mint`/`burn`. No permanent-bug surface found in the three
  non-upgradeable tokens.
- **Treasury write surface CLOSED (M-019).** 12/12 state-changing functions denied on both BaseV2 treasuries;
  LP arithmetic fully reconciled to the wei; freeze not attacker-reachable.
- Neither is payable. No new hypothesis raised.

## 5. Next

The exact-match sources now available make a **legacy-build static review** the highest-value remaining work:
`AmmTreasury.sol` (USDC/USDT impls, `exact_match`) and `AmmStorage.sol` hold the largest in-scope TVL
(USDC LP 91,357.97 / USDT LP 16,872.12) and were only ever probed empirically (S6). Review `_redeem` /
`provideLiquidity` fee math, the 6-decimal conversion, and the storage write surface with the deployed code in
hand. Then the same for `AmmStorageBaseV1` (weETH, in scope).
