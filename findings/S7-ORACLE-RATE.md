# S7 — Oracle update permission + ipToken exchange-rate source

Tick 2026-12-24T23:0xZ (sandbox clock; order by commit). Read-only: `eth_call` on publicnode + local anvil fork.
Nothing was sent to mainnet. Two classes measured: the queued oracle-permission class (s2i) and the
exchange-rate provenance class (new).

Pinned read block: **26,703,379**. Fork base block: **26,703,393**.

---

## M-014 — `IporOracle.updateIndexes` is NOT permissionless ⇒ oracle class CLOSED

The brief's probe assumed `updateIndex(address)`. That selector does not exist on the deployed build, so the
probe would have "failed" for the wrong reason. Selector census of the oracle implementation instead:

```
impl 0xcf7124e93ad63d25b26b67ba79b0bdb53cd71221 (17,898 B) — proxy 0x421C69EAa54646294Db30026aeE80D01988a6876
0x99c26d02  updateIndexes((address,uint256,uint256,uint256)[])              PRESENT
0x72ed080d  updateIndexesAndQuasiIbtPrice((address,uint256,uint256,uint256)[]) PRESENT
0x8853442e  updateIndex(address)                                            ABSENT
0x4fdfb086  isUpdater(address) 0x43d24a5e addUpdater(address) 0x66a6a4bd addAsset(address,uint256) PRESENT
```

OBSERVED — every privileged/update entry point, called from an arbitrary EOA (`--from 0x…DeaDBeef`):

| call | result |
|---|---|
| `updateIndexes([(USDC,1e18,1750000000,0)])` | revert **IPOR_202** (`CALLER_NOT_UPDATER`, `IporOracleErrors.sol:15`) |
| `updateIndexesAndQuasiIbtPrice([(USDC,1e18,1750000000,1e18)])` | revert **IPOR_202** |
| `addUpdater(deadbeef)` | revert `Ownable: caller is not the owner` |
| `addAsset(deadbeef,1750000000)` | revert `Ownable: caller is not the owner` |
| `pause()` | revert **IPOR_011** |

OBSERVED — `isUpdater(x) = 0` for all 16 protocol addresses reachable from the router's 18-field
`getConfiguration()` (`0x476C44E6…`, `0x1F44C5AD…`, `0xcE96800a…`, `0x1d4c4C07…`, `0x4EF45ECc…` openSwap,
`0x11a02a63…`, `0x9A9f6034…` closeSwap, `0x735B3fBc…`, `0x066Cbd24…`, `0x912AE5D9…` poolsService-USDC,
`0xB64F7130…`, `0x769d54D2…`, `0x5a4fc8F9…`, `0xD3486D81…`, `0x3790383f…`, `0x59D9356E…`), plus the router
itself and `deadbeef`. Oracle `owner()` = `0xD92E9F039E4189c342b4067CC61f5d063960D248` — the same key that owns
the router (already recorded in M-009). Oracle is an ERC-1967 proxy (impl slot set, admin slot empty).

OBSERVED — the oracle is live, not stale:

```
getVersion()                                     = 2002
getIndex(USDC)                                   = (39287453750193766, 1248645191802446049)
calculateAccruedIbtPrice(USDC, now)              = 1248657644109661150
```

INFERRED (arithmetic on the two calls above): `quasiIbtPrice` growth = ln(1.248657644109661150 /
1.248645191802446049) = 9.9753e-6 year-fraction = 314.5 s·index; at indexValue 0.039287453750193766/s the
implied gap is **≈ 8,005 s (2.2 h)** between the last publisher update and the pinned block. A stale-index
arbitrage window is therefore not open at measurement time.

**Verdict:** no permissionless path to move `ibtPrice`. The class "attacker writes ibtPrice → `soap` →
ipToken exchange rate" is **CLOSED**. The only remaining oracle risk is compromise of the off-chain updater
key, which is a key-compromise scenario (out of program scope), not a contract bug.

---

## M-015 — ipToken exchange rate is donation-sensitive (balanceOf-derived), and that is NOT payable

OBSERVED (static, `contracts/base/amm/AmmTreasuryBaseV2.sol:85-97` + `contracts/libraries/AmmLib.sol:33-49`):

```
liquidityPool = balanceOf(asset, treasury) + maxWithdraw(ammAssetManagement, treasury)
                - totalCollateralPayFixed - totalCollateralReceiveFixed
                - iporPublicationFee - treasury - totalLiquidationDepositBalance     // int -> toUint256
exchangeRate  = (liquidityPool - soap) * 1e18 / ipToken.totalSupply()
```

The asset leg is a **live `balanceOf`**, not the stored `liquidityPool` bucket. So a plain ERC20 transfer into
the treasury moves the rate.

OBSERVED (fork PoC, `anvil --fork-url`, `cast send` on the fork only):

```
rate_before            1162504825193912102
treasury_steth          25622013893001175          (0.025622013893001175 stETH)
am_maxWithdraw          31387361450873030403
ipsteth_supply          26099860015917816652
-> submit(5 ether) + transfer(treasury, 5e18)     [no mint, no ipToken movement]
treasury_steth          5025622013893001175        (5.025622013893001175 stETH)
ipsteth_supply          26099860015917816652        (UNCHANGED)
rate_after             1354076731832679582         (+16.48 %)
treasury.getLiquidityPoolBalance() = 35341213151644425678
```

INFERRED (closed-form): the mint formula `ipTokenAmount = wadAsset * 1e18 / rate` with
`rate = A*1e18/S` is exactly share-price neutral — a deposit of V yields `floor(V*S/A)` shares and the
post-deposit rate `(A+V)/(S + V*S/A)` is unchanged. The only extractable quantity is flooring loss:

* `floor(V*1e18/rate) = 0` requires `V < rate/1e18` — **1.35 wei of stETH, 1.10 wei of weETH**. Any deposit
  ≥ 2 wei mints ≥ 1 share, so a "mint to zero" theft is bounded by ~1 wei per victim deposit.
* The generic inflation attack (donate D, zero the victim) needs `D > V*S - A`. With the live weETH state
  (`S = 4.38684912160995870e17`, `A = 4.86320372188819783e17` wei) the donation required is on the order of
  `V*S` wei — six orders of magnitude above the pool itself, and unrecoverable because a pure donation mints
  no shares. Not economically viable.
* Deposit-cap griefing by donation is also out: `router.getAmmPoolsParams(stETH|weETH)` returns
  `(4294967295000000000000000000, 50, 500)` = `uint32` max ⇒ cap ≈ 4.29e9 tokens.

**Verdict:** donation sensitivity is a design property (informational at most), **no-finding**.

HYPOTHESIS (precisely scoped, currently BLOCKED): the *profitable* direction is to **depress** the rate, not
raise it — opening a swap moves collateral out of the LP bucket into `collatPF/RF` and raises `soap`, both of
which lower `(liquidityPool - soap)`. An attacker could then mint ipTokens at the depressed rate, close the
swap (rate restored) and redeem at a profit of roughly `Δrate/rate` minus the 0.8 %/yr pro-rata fee and the
0.5 % redeem fee. Magnitude is set by collateral/notional, so a 10x swap of notional N shifts the rate by
~`N/10 / LP`. **Blocker:** both `openSwap` and `closeSwap` take `AmmTypes.RiskIndicatorsInputs` verified
against `messageSigner` (EIP-712) — `AmmOpenSwapServiceBaseV1.sol:19`, `AmmCloseSwapServiceBaseV1.sol:115-366`.
An external attacker holds no such signature, and `setMessageSigner` is owner-gated (M-009). Not reportable
until a signed order is replayable; kept as the sharpest open lead.

### Address corrections (measured, replacing ambiguous abbreviations in S1)

```
ipstETH = 0xc40431b6C510AeB45Fbb5e21E40D49F12b0c1F0c   (from AmmPoolsServiceStEth.ipToken())
ipweETH = 0xaC5B04988BC71bEE96f8D93040777Db3ef166125   (from AmmPoolsServiceWeEth.ipToken())
stETH   poolsService 0xcd96ba8995e6e0146df363b80e6f1f2b93fbebbc  storage 0x08a8Ec037DF2e54194B397cd7c761631440197c6
        treasury 0x63395EDAF74a80aa1155dB7Cd9BBA976a88DeE4E  AM 0xB8a451107A9f87FDe481D4D686247D6e43Ed715e  redeemFeeRate 5e15
```

OBSERVED weETH live identity re-check: `treasury.getLiquidityPoolBalance() = 486320372188819783`,
`ipweETH.totalSupply() = 438684912160995870`, `getIpTokenExchangeRate(weETH) = 1108586957762390199`;
`rate × supply = 486320372188819783.3` ⇒ matches the LP balance to <1 wei (soap ≈ 0, no open swaps).

---

## Commands (reproducible)

```bash
# oracle identity / permission (publicnode, pinned)
cast call 0xcd96ba8995e6e0146df363b80e6f1f2b93fbebbc "iporOracle()(address)" -b 26703379 -r $R   # 0x421C69EA…
cast call 0x421C69EAa54646294Db30026aeE80D01988a6876 "isUpdater(address)(uint256)" 0x…DeaDBeef -b 26703379 -r $R
cast call 0x421C69EAa54646294Db30026aeE80D01988a6876 \
  "$(cast calldata 'updateIndexes((address,uint256,uint256,uint256)[])' \
      '[(0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48,1000000000000000000,1750000000,0)]')" \
  --from 0x00000000000000000000000000000000DeaDBeef -b 26703379 -r $R        # IPOR_202

# rate provenance (fork only)
anvil --fork-url $R --port 8545 --silent &
cast call 0x16d104009964e694761C0bf09d7Be49B7E3C26fd "getIpTokenExchangeRate(address)(uint256)" $STETH -r http://127.0.0.1:8545
cast send $STETH "submit(address)" 0x0 --value 5ether --unlocked --from 0xf39Fd6e51aad88F6F4ce6aB8827279cffFb92266 -r http://127.0.0.1:8545
cast send $STETH "transfer(address,uint256)" 0x63395EDAF74a80aa1155dB7Cd9BBA976a88DeE4E 5e18 --unlocked --from 0xf39F…2266 -r http://127.0.0.1:8545
```

Raw output: `findings/snapshots/<ts>/{baseline,donation,caps,rate-before}.raw`.
