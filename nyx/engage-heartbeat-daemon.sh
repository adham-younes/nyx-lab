#!/usr/bin/env bash
# Idempotent launcher for the engagement heartbeat loop. Safe to call on every boot
# and from every session start; only one loop can run (pgrep guard + pidfile).
set -uo pipefail
REPO=/workspace/project/nyx-lab
# /lab is a symlink recreated at boot; never depend on it being ready
if [ ! -d /lab/var ]; then
  [ -d /workspace/lab ] && ln -sfn /workspace/lab /lab 2>/dev/null || true
fi
RUN=/lab/var/run
LOG=/lab/var/log/nyx-heartbeat.log
if ! mkdir -p "$RUN" "$(dirname "$LOG")" 2>/dev/null; then
  RUN="$REPO/state/engage/run"
  LOG="$REPO/state/engage/heartbeat.log"
fi
PIDF="$RUN/nyx-heartbeat.pid"
INTERVAL=${NYX_HB_INTERVAL:-180}

mkdir -p "$RUN" "$(dirname "$LOG")" 2>/dev/null || true

if pgrep -f "while true; do bash .*engage-heartbeat\.sh" >/dev/null 2>&1; then
  echo "HEARTBEAT_ALREADY_UP pid=$(pgrep -f "while true; do bash .*engage-heartbeat\.sh" | head -1)"
  exit 0
fi

setsid bash -c "while true; do bash $REPO/nyx/engage-heartbeat.sh >>$LOG 2>&1; sleep $INTERVAL; done" \
  >>"$LOG" 2>&1 </dev/null &
echo $! >"$PIDF"
chmod 600 "$PIDF" "$LOG" 2>/dev/null || true
sleep 1
echo "HEARTBEAT_STARTED pid=$(cat "$PIDF") interval=${INTERVAL}s"
