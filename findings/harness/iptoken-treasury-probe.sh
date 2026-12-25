#!/usr/bin/env bash
# S11 probe: ipToken mint/burn gating, router routing refusal, BaseV2 treasury write surface,
# and the exact LP decomposition on the stETH / weETH pools. Read-only: eth_call + eth_getStorageAt.
# Usage: RPC=https://ethereum-rpc.publicnode.com ./iptoken-treasury-probe.sh [outdir]
set -uo pipefail
RPC="${RPC:-https://ethereum-rpc.publicnode.com}"
OUT="${1:-$(dirname "$0")/../snapshots/$(date -u +%Y%m%dT%H%M%SZ)}"
CAST="${FOUNDRY_BIN:-$HOME/.foundry/bin}/cast"
mkdir -p "$OUT"
ATK=0x00000000000000000000000000000000DeaDBeef

ROUTER=0x16d104009964e694761C0bf09d7Be49B7E3C26fd
IPUSDC=0x7c0e72f431FD69560D951e4C04A4de3657621a88
IPSTETH=0xc40431b6C510AeB45Fbb5e21E40D49F12b0c1F0c
IPWEETH=0xaC5B04988BC71bEE96f8D93040777Db3ef166125
T_STETH=0x63395EDAF74a80aa1155dB7Cd9BBA976a88DeE4E
T_WEETH=0xcC2fF2D38666723ea56c122097F6215B90d74196
STETH=0xae7ab96520DE3A18E5e111B5EaAb095312D7fE84
WEETH=0xCd5fE23C85820F7B72D0926FC9b05b43E359b7ee
S_STETH=0x08a8Ec037DF2e54194B397cd7c761631440197c6
S_WEETH=0x77Fe3a8E8d1d73Df54Ca07674Bf1bD6C5841e3b5
AM_STETH=0xB8a451107A9f87FDe481D4D686247D6e43Ed715e
AM_WEETH=0x087b40429637F5366175b1C9379613b01d00a860

BLK=$("$CAST" block-number --rpc-url "$RPC")
echo "RPC=$RPC pin=$BLK" | tee "$OUT/probe.raw"

q() { echo "### $*" | tee -a "$OUT/probe.raw"; "$@" 2>&1 | tee -a "$OUT/probe.raw"; echo | tee -a "$OUT/probe.raw"; }

echo "== ipToken identity" | tee -a "$OUT/probe.raw"
for t in "$IPUSDC" "$IPSTETH" "$IPWEETH"; do
  q "$CAST" call "$t" "owner()(address)" -b "$BLK" --rpc-url "$RPC"
  q "$CAST" call "$t" "getAsset()(address)" -b "$BLK" --rpc-url "$RPC"
  q "$CAST" call "$t" "totalSupply()(uint256)" -b "$BLK" --rpc-url "$RPC"
  q "$CAST" storage "$t" 7 -b "$BLK" --rpc-url "$RPC"   # manager slot
done

echo "== mint/burn gating" | tee -a "$OUT/probe.raw"
q "$CAST" call "$ROUTER" "mint(address,uint256)" "$ATK" 1000000000000000000 --from "$ATK" -b "$BLK" --rpc-url "$RPC"
q "$CAST" call "$ROUTER" "burn(address,uint256)" "$ATK" 1000000000000000000 --from "$ATK" -b "$BLK" --rpc-url "$RPC"
for t in "$IPUSDC" "$IPSTETH" "$IPWEETH"; do
  q "$CAST" call "$t" "mint(address,uint256)" "$ATK" 1000000000000000000 --from "$ATK" -b "$BLK" --rpc-url "$RPC"
  q "$CAST" call "$t" "burn(address,uint256)" "$ATK" 1 --from "$ATK" -b "$BLK" --rpc-url "$RPC"
done

echo "== treasury write surface" | tee -a "$OUT/probe.raw"
for t in "$T_STETH" "$T_WEETH"; do
  for c in "addPauseGuardians(address[])" "confirmTransferOwnership()" "depositToAssetManagementInternal(uint256)" \
           "initialize(bool)" "pause()" "removePauseGuardians(address[])" "renounceOwnership()" \
           "transferOwnership(address)" "unpause()" "upgradeTo(address)" \
           "withdrawAllFromAssetManagementInternal()" "withdrawFromAssetManagementInternal(uint256)"; do
    case "$c" in
      *"(address[])"*) a="[$ATK]" ;;
      *"(uint256)"*)   a="1000000000000000000" ;;
      *"(address)"*)   a="$ATK" ;;
      *"(bool)"*)      a="false" ;;
      *)               a="" ;;
    esac
    q "$CAST" call "$t" "$c" $a --from "$ATK" -b "$BLK" --rpc-url "$RPC"
  done
done

echo "== LP decomposition" | tee -a "$OUT/probe.raw"
for pair in "$T_STETH $STETH $S_STETH $AM_STETH" "$T_WEETH $WEETH $S_WEETH $AM_WEETH"; do
  set -- $pair
  q "$CAST" call "$1" "getLiquidityPoolBalance()(uint256)" -b "$BLK" --rpc-url "$RPC"
  q "$CAST" call "$2" "balanceOf(address)(uint256)" "$1" -b "$BLK" --rpc-url "$RPC"
  q "$CAST" call "$4" "maxWithdraw(address)(uint256)" "$1" -b "$BLK" --rpc-url "$RPC"
  q "$CAST" call "$3" "getBalance()((uint256,uint256,uint256,uint256,uint256))" -b "$BLK" --rpc-url "$RPC"
done
q "$CAST" call "$ROUTER" "getIpTokenExchangeRate(address)(uint256)" "$STETH" -b "$BLK" --rpc-url "$RPC"
q "$CAST" call "$IPSTETH" "totalSupply()(uint256)" -b "$BLK" --rpc-url "$RPC"
