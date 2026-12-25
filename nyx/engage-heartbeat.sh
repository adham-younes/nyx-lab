#!/usr/bin/env bash
# Local continuity loop for the IPOR engagement. Independent of cloud automation quota.
# Records pool identity buckets + pause state; appends to state/engage/heartbeat.jsonl;
# pushes when a value drifts or after an hour without a push.
set -uo pipefail

REPO=/workspace/project/nyx-lab
RPC=${NYX_RPC:-https://ethereum-rpc.publicnode.com}
CHROOT=/workspace/kali
STATE_DIR="$REPO/state/engage"
HB="$STATE_DIR/heartbeat.jsonl"
LOCK=/lab/var/run/nyx-heartbeat-run.lock

ROUTER=0x16d104009964e694761C0bf09d7Be49B7E3C26fd
STORAGE_USDC=0xB3d1c1aB4D30800162da40eb18B3024154924ba5
STORAGE_USDT=0x364f116352EB95033D73822bA81257B8c1f5B1CE
TREASURY_WEETH=0xcC2fF2D38666723ea56c122097F6215B90d74196
TREASURY_STETH=0x63395EDAF74a80aa1155dB7Cd9BBA976a88DeE4E

if exec 9>"$LOCK" 2>/dev/null; then flock -n 9 || exit 0; fi

jcall() {  # $1=address $2=sig $3.. = args ; prints compact JSON
  local addr=$1 sig=$2; shift 2
  sudo -n chroot "$CHROOT" bash -c "PATH=/root/.foundry/bin:\$PATH cast call $addr \"$sig\" $* --rpc-url $RPC --json 2>/dev/null" \
    | tr -d '\n' | tr -s ' '
}

block=$(sudo -n chroot "$CHROOT" bash -c "PATH=/root/.foundry/bin:\$PATH cast block-number --rpc-url $RPC 2>/dev/null" | tail -1)
if [ -z "$block" ]; then echo "$(date -u +%FT%TZ) rpc_fail" >> "$STATE_DIR/heartbeat-errors.log"; exit 0; fi

usdc=$(jcall "$STORAGE_USDC" "getExtendedBalance()(uint256,uint256,uint256,uint256,uint256,uint256)")
usdt=$(jcall "$STORAGE_USDT" "getExtendedBalance()(uint256,uint256,uint256,uint256,uint256,uint256)")
weeth=$(jcall "$TREASURY_WEETH" "getLiquidityPoolBalance()(int256)")
steth=$(jcall "$TREASURY_STETH" "getLiquidityPoolBalance()(int256)")
p_swap=$(jcall "$ROUTER" "paused(bytes4)(bool)" "0x57a4aa30" | tr -d '"')
p_prov=$(jcall "$ROUTER" "paused(bytes4)(bool)" "0xe8bd543f" | tr -d '"')

line=$(printf '{"utc":"%s","block":%s,"usdc_ext":%s,"usdt_ext":%s,"weeth_lp":%s,"steth_lp":%s,"swap_open_paused":%s,"usdc_provide_paused":%s}' \
  "$(date -u +%FT%TZ)" "$block" "${usdc:-null}" "${usdt:-null}" "${weeth:-null}" "${steth:-null}" "${p_swap:-null}" "${p_prov:-null}")

touch "$HB"
drift=0
prev=$(tail -1 "$HB")
if [ -n "$prev" ]; then drift=$(/usr/local/bin/python "$REPO/nyx/heartbeat-drift.py" "$prev" "$line"); fi
echo "$line" >> "$HB"

last_push=$(cat "$STATE_DIR/.last_push" 2>/dev/null || echo 0)
now=$(date +%s)
cd "$REPO" || exit 0
if [ "$drift" = "1" ] || [ $((now - last_push)) -ge 3300 ]; then
  git add state/engage/heartbeat.jsonl >/dev/null 2>&1
  git -c user.name=openhands -c user.email=openhands@all-hands.dev commit -q -m "heartbeat $(date -u +%FT%TZ) block=$block drift=$drift" >/dev/null 2>&1
  if timeout 60 git push -q "https://${GITHUB_TOKEN}@github.com/adham-younes/nyx-lab.git" HEAD:nyx/engage-state >/dev/null 2>&1; then
    echo "$now" > "$STATE_DIR/.last_push"
  fi
  # root-owned git objects would break the operator's own git commands
  if [ "$(id -u)" = "0" ] && [ -n "${SUDO_UID:-}" ]; then
    chown -R "$SUDO_UID:${SUDO_GID:-$SUDO_UID}" "$REPO/.git" 2>/dev/null || true
  fi
fi
echo "$line"
