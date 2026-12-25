#!/usr/bin/env bash
# Trust-graph probe (READ-ONLY, eth_call/eth_getCode/eth_getStorageAt only).
#
# Tests three falsifiable claims about the wiring the in-scope contracts trust:
#   H1  every dependency an in-scope contract points at exists (has code) and is
#       the contract S1/S12 recorded;
#   H2  the router's mutable wiring slots (StorageLibBaseV1.AssetServices,
#       slot 1000012) resolve to the expected per-asset services;
#   H3  no non-owner can re-point that wiring (setAssetServices /
#       setAmmGovernancePoolConfiguration / setMessageSigner /
#       addAppointedToRebalanceInAmm) and no non-owner can upgrade any
#       in-scope proxy.
# usage: bash trust-graph-probe.sh [block|latest]
set -u
export PATH="$HOME/.foundry/bin:$PATH"
R=${RPC:-https://ethereum-rpc.publicnode.com}
PIN=${1:-latest}
if [ "$PIN" = latest ]; then B=(); else B=(-b "$PIN"); fi
c() { cast call --rpc-url "$R" "${B[@]}" "$@"; }
st() { cast storage --rpc-url "$R" "${B[@]}" "$@"; }
code() { cast code --rpc-url "$R" "${B[@]}" "$1" | wc -c; }
EOA=0x000000000000000000000000000000000000dEaD
AS=1000012   # StorageLibBaseV1.StorageId.AssetServices

ROUTER=0x16d104009964e694761C0bf09d7Be49B7E3C26fd
STETH=0xae7ab96520DE3A18E5e111B5EaAb095312D7fE84
WEETH=0xCd5fE23C85820F7B72D0926FC9b05b43E359b7ee
USDC=0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48
USDT=0xdAC17F958D2ee523a2206206994597C13D831ec7
T_STETH=0x63395EDAF74a80aa1155dB7Cd9BBA976a88DeE4E
T_WEETH=0xcC2fF2D38666723ea56c122097F6215B90d74196
T_USDC=0x137000352B4ed784e8fa8815d225c713AB2e7Dc9
T_USDT=0x28BC58e600eF718B9E97d294098abecb8c96b687
S_STETH=0x08a8ec037df2e54194b397cd7c761631440197c6
S_WEETH=0x77Fe3a8E8d1d73Df54Ca07674Bf1bD6C5841e3b5
S_USDC=0xB3d1c1aB4D30800162da40eb18B3024154924ba5
S_USDT=0x364f116352EB95033D73822bA81257B8c1f5B1CE
AM_STETH=0xB8a451107A9f87FDe481D4D686247D6e43Ed715e
AM_WEETH=0x087b40429637F5366175b1c9379613b01d00a860
AM_USDC=0x43Ee0243eA8CF02f7087d8B16C8D2007CC9c7cA2
AM_USDT=0xAbAb980f0eCB232D52f422C6B68D25C3d0c18E3e
IPSTETH=0xc40431b6C510AeB45Fbb5e21E40D49F12b0c1F0c
IPWEETH=0xaC5B04988BC71bEE96f8D93040777Db3ef166125
IPUSDC=0x7c0e72f431FD69560D951e4C04A4de3657621a88
IPUSDT=0x9Bd2177027edEE300DC9F1fb88F24DB6e5e1edC6
EIP1967_IMPL=0x360894a13ba1a3210667c828492db98dca3e2076cc3735a920a3ca505d382bbc

block=$(cast block-number --rpc-url "$R" 2>/dev/null || echo unknown)
echo "# TRUST-GRAPH PROBE  block=$block  rpc=$R  pin=$PIN  caller=$EOA"

echo "## A. in-scope code size + EIP-1967 impl"
for p in ROUTER:$ROUTER T_STETH:$T_STETH T_WEETH:$T_WEETH T_USDC:$T_USDC T_USDT:$T_USDT \
         S_STETH:$S_STETH S_WEETH:$S_WEETH S_USDC:$S_USDC S_USDT:$S_USDT; do
  n=${p%%:*}; a=${p#*:}
  echo "code $n $a = $(( $(code "$a") / 2 - 1 )) bytes  impl=$(st "$a" $EIP1967_IMPL | cut -c27-66)"
done
for p in IPSTETH:$IPSTETH IPWEETH:$IPWEETH IPUSDC:$IPUSDC IPUSDT:$IPUSDT; do
  n=${p%%:*}; a=${p#*:}
  echo "code $n $a = $(( $(code "$a") / 2 - 1 )) bytes"
done

echo "## B. BaseV2 treasury immutables (constructor-baked, not storage)"
for p in T_STETH:$T_STETH T_WEETH:$T_WEETH; do
  n=${p%%:*}; a=${p#*:}
  echo "$n asset         = $(c "$a" 'asset()(address)')"
  echo "$n assetDecimals = $(c "$a" 'assetDecimals()(uint256)')"
  echo "$n router        = $(c "$a" 'router()(address)')"
  echo "$n ammStorage    = $(c "$a" 'ammStorage()(address)')"
  echo "$n ammAssetMgmt  = $(c "$a" 'ammAssetManagement()(address)')"
  echo "$n owner         = $(c "$a" 'owner()(address)')"
  echo "$n paused        = $(c "$a" 'paused()(bool)')"
done

echo "## C. legacy treasury getConfiguration()"
for p in T_USDC:$T_USDC T_USDT:$T_USDT; do
  n=${p%%:*}; a=${p#*:}
  echo "$n getConfiguration = $(c "$a" 'getConfiguration()(address,uint256,address,address,address)')"
  echo "$n owner            = $(c "$a" 'owner()(address)')"
  echo "$n paused           = $(c "$a" 'paused()(bool)')"
done

echo "## D. storage getConfiguration() -> (ammTreasury, router)"
for p in S_STETH:$S_STETH S_WEETH:$S_WEETH S_USDC:$S_USDC S_USDT:$S_USDT; do
  n=${p%%:*}; a=${p#*:}
  echo "$n getConfiguration = $(c "$a" 'getConfiguration()(address,address)')"
done

echo "## E. asset-management vaults (out-of-scope dependencies holding in-scope funds)"
for p in AM_STETH:$AM_STETH T_STETH:$T_STETH AM_WEETH:$AM_WEETH T_WEETH:$T_WEETH \
         AM_USDC:$AM_USDC T_USDC:$T_USDC AM_USDT:$AM_USDT T_USDT:$T_USDT; do
  n=${p%%:*}; a=${p#*:}
  echo "am $n code=$(( $(code "$a") / 2 - 1 ))B asset=$(c "$a" 'asset()(address)' 2>/dev/null) owner=$(c "$a" 'owner()(address)' 2>/dev/null)"
  echo "am $n totalAssets=$(c "$a" 'totalAssets()(uint256)' 2>/dev/null) totalSupply=$(c "$a" 'totalSupply()(uint256)' 2>/dev/null) paused=$(c "$a" 'paused()(bool)' 2>/dev/null)"
done
echo "am maxWithdraw/maxDeposit(treasury)"
echo "am STETH w=$(c "$AM_STETH" 'maxWithdraw(address)(uint256)' $T_STETH 2>/dev/null) d=$(c "$AM_STETH" 'maxDeposit(address)(uint256)' $T_STETH 2>/dev/null)"
echo "am WEETH w=$(c "$AM_WEETH" 'maxWithdraw(address)(uint256)' $T_WEETH 2>/dev/null) d=$(c "$AM_WEETH" 'maxDeposit(address)(uint256)' $T_WEETH 2>/dev/null)"
echo "am USDC  w=$(c "$AM_USDC" 'maxWithdraw(address)(uint256)' $T_USDC 2>/dev/null) d=$(c "$AM_USDC" 'maxDeposit(address)(uint256)' $T_USDC 2>/dev/null)"
echo "am USDT  w=$(c "$AM_USDT" 'maxWithdraw(address)(uint256)' $T_USDT 2>/dev/null) d=$(c "$AM_USDT" 'maxDeposit(address)(uint256)' $T_USDT 2>/dev/null)"

echo "## F. router mutable wiring"
echo "router owner          = $(st "$ROUTER" 1000000)"
echo "router appointedOwner = $(st "$ROUTER" 1000001)"
echo "router reentrancyStat = $(st "$ROUTER" 1000004)"
echo "router messageSigner  = $(st "$ROUTER" 1000009)"
echo "router stEth          = $(c "$ROUTER" 'stEth()(address)')"
echo "router weEth          = $(c "$ROUTER" 'weEth()(address)')"
echo "router ammPoolsService(immutable)        = $(c "$ROUTER" 'ammPoolsService()(address)')"
echo "router ammOpenSwapService(immutable)     = $(c "$ROUTER" 'ammOpenSwapService()(address)')"
echo "router ammCloseSwapServiceUsdc(immutable)= $(c "$ROUTER" 'ammCloseSwapServiceUsdc()(address)')"
echo "router ammCloseSwapServiceUsdt(immutable)= $(c "$ROUTER" 'ammCloseSwapServiceUsdt()(address)')"
echo "router ammGovernanceService(immutable)   = $(c "$ROUTER" 'ammGovernanceService()(address)')"
for a in $(c "$ROUTER" 'ammPoolsService()(address)') $(c "$ROUTER" 'ammOpenSwapService()(address)') $(c "$ROUTER" 'ammCloseSwapServiceUsdc()(address)') $(c "$ROUTER" 'ammCloseSwapServiceUsdt()(address)') $(c "$ROUTER" 'ammGovernanceService()(address)'); do
  echo "code immutable service $a = $(( $(code "$a") / 2 - 1 )) bytes"
done
for p in USDC:$USDC USDT:$USDT STETH:$STETH WEETH:$WEETH; do
  n=${p%%:*}; a=${p#*:}
  base=$(cast keccak $(cast abi-encode "f(address,uint256)" "$a" $AS))
  echo "AssetServices[$n] base=$base poolsService=$(st "$ROUTER" "$base" 0 | cut -c27-66) openSwap=$(st "$ROUTER" "$base" 1 | cut -c27-66) closeSwap=$(st "$ROUTER" "$base" 2 | cut -c27-66)"
  echo "govConfig[$n] = $(c "$ROUTER" 'getAmmGovernancePoolConfiguration(address)((address,uint256,address,address,address,address,address,address,address))' "$a")"
  echo "params[$n]    = $(c "$ROUTER" 'getAmmPoolsParams(address)((uint32,uint32,uint16))' "$a")"
done
echo "code ammPoolsTreasury 0x558c8eb91F6fd83FC5C995572c3515E2DAF7b7e0 = $(( $(code 0x558c8eb91F6fd83FC5C995572c3515E2DAF7b7e0) / 2 - 1 )) bytes"
echo "code ammCharlieTreasury 0x75DC10597861B687ea1c6F955cDDA0c913E2299f = $(( $(code 0x75DC10597861B687ea1c6F955cDDA0c913E2299f) / 2 - 1 )) bytes"

echo "## G. non-owner gate probes (caller=$EOA, eth_call only, no tx)"
gov_value="(1,0x000000000000000000000000000000000000dEaD,0x000000000000000000000000000000000000dEaD,0x000000000000000000000000000000000000dEaD,0x000000000000000000000000000000000000dEaD,0x000000000000000000000000000000000000dEaD,0x000000000000000000000000000000000000dEaD,0x000000000000000000000000000000000000dEaD)"
svc_value="(0x000000000000000000000000000000000000dEaD,0x000000000000000000000000000000000000dEaD,0x000000000000000000000000000000000000dEaD)"
echo "setAssetServices                -> $(c --from $EOA "$ROUTER" 'setAssetServices(address,(address,address,address))' "$USDC" "$svc_value" 2>&1 | tail -1)"
echo "setAmmGovernancePoolConfig      -> $(c --from $EOA "$ROUTER" 'setAmmGovernancePoolConfiguration(address,(uint8,address,address,address,address,address,address,address))' "$USDC" "$gov_value" 2>&1 | tail -1)"
echo "setAssetLensData                -> $(c --from $EOA "$ROUTER" 'setAssetLensData(address,(uint8,address,address,address,address,address))' "$USDC" "(1,0x000000000000000000000000000000000000dEaD,0x000000000000000000000000000000000000dEaD,0x000000000000000000000000000000000000dEaD,0x000000000000000000000000000000000000dEaD,0x000000000000000000000000000000000000dEaD)" 2>&1 | tail -1)"
echo "setMessageSigner                -> $(c --from $EOA "$ROUTER" 'setMessageSigner(address)' $EOA 2>&1 | tail -1)"
echo "addAppointedToRebalanceInAmm    -> $(c --from $EOA "$ROUTER" 'addAppointedToRebalanceInAmm(address,address)' "$STETH" $EOA 2>&1 | tail -1)"
echo "setAmmPoolsParams               -> $(c --from $EOA "$ROUTER" 'setAmmPoolsParams(address,uint32,uint32,uint16)' "$STETH" 1 1 1 2>&1 | tail -1)"
echo "depositToAssetManagement        -> $(c --from $EOA "$ROUTER" 'depositToAssetManagement(address,uint256)' "$STETH" 1 2>&1 | tail -1)"
echo "withdrawFromAssetManagement     -> $(c --from $EOA "$ROUTER" 'withdrawFromAssetManagement(address,uint256)' "$STETH" 1 2>&1 | tail -1)"
echo "withdrawAllFromAssetManagement  -> $(c --from $EOA "$ROUTER" 'withdrawAllFromAssetManagement(address)' "$STETH" 2>&1 | tail -1)"
echo "transferToTreasury              -> $(c --from $EOA "$ROUTER" 'transferToTreasury(address,uint256)' "$STETH" 1 2>&1 | tail -1)"
echo "transferToCharlieTreasury       -> $(c --from $EOA "$ROUTER" 'transferToCharlieTreasury(address,uint256)' "$STETH" 1 2>&1 | tail -1)"

echo "## H. non-owner upgradeTo() on every in-scope proxy"
for p in ROUTER:$ROUTER T_STETH:$T_STETH T_WEETH:$T_WEETH T_USDC:$T_USDC T_USDT:$T_USDT \
         S_STETH:$S_STETH S_WEETH:$S_WEETH S_USDC:$S_USDC S_USDT:$S_USDT; do
  n=${p%%:*}; a=${p#*:}
  echo "upgradeTo $n -> $(c --from $EOA "$a" 'upgradeTo(address)' $EOA 2>&1 | tail -1)"
done
echo "# END"
