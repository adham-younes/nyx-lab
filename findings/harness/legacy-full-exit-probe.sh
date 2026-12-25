#!/usr/bin/env bash
# s2t_legacy_full_exit — READ-ONLY fork drain: every ipToken holder redeems its whole balance,
# largest first, so the pool's exit solvency can be measured end to end.
# usage: bash legacy-full-exit-probe.sh <pin> <outdir> [USDC|USDT]
set -uo pipefail
export PATH="$HOME/.foundry/bin:$PATH"
RPC="${RPC:-https://ethereum-rpc.publicnode.com}"
PIN="${1:-26704379}"
OUT="${2:-$(dirname "$0")/../snapshots/$(date -u +%Y%m%dT%H%M%SZ)}"
ASSET="${3:-USDC}"
PORT="${PORT:-8553}"
FORK="http://127.0.0.1:$PORT"
mkdir -p "$OUT"

ROUTER=0x16d104009964e694761C0bf09d7Be49B7E3C26fd
case "$ASSET" in
  USDC) K=0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48; T=0x137000352B4ed784e8fa8815d225c713AB2e7Dc9
        S=0xB3d1c1aB4D30800162da40eb18B3024154924ba5; IP=0x7c0e72f431FD69560D951e4C04A4de3657621a88
        AM=0x43Ee0243eA8CF02f7087d8B16C8D2007CC9c7cA2; SEL="redeemFromAmmPoolUsdc(address,uint256)";;
  USDT) K=0xdAC17F958D2ee523a2206206994597C13D831ec7; T=0x28BC58e600eF718B9E97d294098abecb8c96b687
        S=0x364f116352EB95033D73822bA81257B8c1f5B1CE; IP=0x9Bd2177027edEE300DC9F1fb88F24DB6e5e1edC6
        AM=0xAbAb980f0eCB232D52f422C6B68D25C3d0c18E3e; SEL="redeemFromAmmPoolUsdt(address,uint256)";;
esac

c() { local to=$1 f=$2; shift 2; cast call "$to" "$f" "$@" --rpc-url "$FORK" 2>&1 | tr '\n' ' '; }
n() { grep -oE '^[0-9]+' <<<"$1" | head -1; }
state() {
  echo "  supply=$(n "$(c "$IP" 'totalSupply()(uint256)')") float=$(n "$(c "$K" 'balanceOf(address)(uint256)' "$T")")" \
       "router=$(n "$(c "$K" 'balanceOf(address)(uint256)' "$ROUTER")")" \
       "am_maxWithdraw=$(n "$(c "$AM" 'maxWithdraw(address)(uint256)' "$T")")"
  echo "  stored=$(c "$S" 'getExtendedBalance()((uint256,uint256,uint256,uint256,uint256,uint256))')"
  echo "  lens=$(c "$ROUTER" 'getAmmBalance(address)((uint256,uint256,uint256,uint256))' "$K")"
}

echo "# $ASSET full-exit drain, pin=$PIN rpc=$RPC"
pkill -f "anvil.*--port $PORT" 2>/dev/null; sleep 1
anvil --fork-url "$RPC" --fork-block-number "$PIN" --port "$PORT" --chain-id 1 > "$OUT/anvil-$ASSET.log" 2>&1 &
for _ in $(seq 1 40); do cast chain-id --rpc-url "$FORK" >/dev/null 2>&1 && break; sleep 1; done

echo "## pre"; state
# holder list: read from the saved ethplorer dump when present, else fetch
HL="$OUT/holders-$ASSET.txt"
if [ ! -s "$HL" ]; then
  curl -s --max-time 30 "https://api.ethplorer.io/getTopTokenHolders/$IP?apiKey=freekey&limit=1000" \
   | python3 -c "
import json,sys
d=json.load(sys.stdin)
for x in sorted(d['holders'],key=lambda y:-int(y['rawBalance'])):
    print(x['address'], int(x['rawBalance']))
" > "$HL"
fi
echo "## holders: $(wc -l < "$HL")"

total_paid=0; fails=0
while read -r H AMT; do
  [ -z "${H:-}" ] && continue
  bal=$(n "$(c "$IP" 'balanceOf(address)(uint256)' "$H")")
  [ "${bal:-0}" = "0" ] && { echo "  skip $H (balance 0)"; continue; }
  cast rpc anvil_setBalance "$H" 0x8ac7230489e80000 --rpc-url "$FORK" >/dev/null 2>&1
  cast rpc anvil_impersonateAccount "$H" --rpc-url "$FORK" >/dev/null 2>&1
  t0=$(n "$(c "$K" 'balanceOf(address)(uint256)' "$H")")
  res=$(cast send "$ROUTER" "$SEL" "$H" "$bal" --from "$H" --unlocked --gas-limit 4000000 \
        --json --rpc-url "$FORK" 2>&1)
  st=$(grep -oE '"status":"0x[0-9a-f]+"' <<<"$res" | head -1 | grep -oE '0x[0-9a-f]+')
  if [ "$st" = "0x1" ]; then
    t1=$(n "$(c "$K" 'balanceOf(address)(uint256)' "$H")")
    paid=$((t1-t0)); total_paid=$((total_paid+paid))
    echo "  OK   $H ip=$bal paid=$paid"
  else
    fails=$((fails+1))
    err=$(grep -oE '"error":"[^"]*"' <<<"$res" | head -1)
    echo "  FAIL $H ip=$bal $err"
  fi
done < "$HL"
echo "## post: total_paid=$total_paid fails=$fails"; state
echo "## done"
