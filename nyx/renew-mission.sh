#!/usr/bin/env bash
# Renewal mechanism: reads the operator code from STDIN (never argv), issues a grant,
# verifies it against the first scope entry, and journals the outcome.
# Usage: printf '%s' '<code>' | renew-mission.sh --objective "..." --include A [B ...] [--tools t1 t2] [--ttl N]
set -uo pipefail
GATE=${NYX_GATE:-/lab/bin/gate}
LOG=/workspace/project/nyx-lab/state/engage/renewals.jsonl

OBJ=""; INC=(); TOOLS=(); TTL=120
while [ $# -gt 0 ]; do
  case "$1" in
    --objective) OBJ=$2; shift 2 ;;
    --include) shift; while [ $# -gt 0 ] && [ "${1#--}" = "$1" ]; do INC+=("$1"); shift; done ;;
    --tools) shift; while [ $# -gt 0 ] && [ "${1#--}" = "$1" ]; do TOOLS+=("$1"); shift; done ;;
    --ttl) TTL=$2; shift 2 ;;
    *) echo "renew: unknown argument $1" >&2; exit 64 ;;
  esac
done
if [ -z "$OBJ" ] || [ ${#INC[@]} -eq 0 ]; then
  echo "usage: printf '%s' '<code>' | $0 --objective O --include A [B ...] [--tools t...] [--ttl N]" >&2
  exit 64
fi

args=(--objective "$OBJ" --include "${INC[@]}" --ttl "$TTL")
[ ${#TOOLS[@]} -gt 0 ] && args+=(--tools "${TOOLS[@]}")

out=$("$GATE" issue --operator-code-stdin "${args[@]}" 2>&1); rc=$?
if [ $rc -ne 0 ]; then
  printf '{"utc":"%s","ok":false,"rc":%d,"objective":"%s","include":"%s","error":"%s"}\n' \
    "$(date -u +%FT%TZ)" "$rc" "$OBJ" "${INC[*]}" "$(echo "$out" | tr -d '"' | head -c 200)" >> "$LOG"
  echo "RENEWAL_DENIED rc=$rc"
  echo "$out" | head -3
  exit $rc
fi

gpath=$(echo "$out" | python3 -c 'import json,sys;print(json.load(sys.stdin)["grant_path"])')
gid=$(python3 -c 'import json;print(json.load(open("'"$gpath"'"))["grant"]["grant_id"])')
exp=$(python3 -c 'import json;print(json.load(open("'"$gpath"'"))["grant"]["exp"])')
printf '{"utc":"%s","ok":true,"grant_id":"%s","objective":"%s","include":"%s","ttl":%s,"exp":%s,"path":"%s"}\n' \
  "$(date -u +%FT%TZ)" "$gid" "$OBJ" "${INC[*]}" "$TTL" "$exp" "$gpath" >> "$LOG"

tool=${TOOLS[0]:-nmap}
ver=$("$GATE" verify --grant "$gpath" --target "${INC[0]}" --tool "$tool" 2>&1)
vrc=$?
echo "RENEWAL_OK grant=$gid exp=$exp path=$gpath"
echo "verify(${INC[0]}, $tool): rc=$vrc $(echo "$ver" | head -c 160)"
exit 0
