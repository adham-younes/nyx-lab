#!/usr/bin/env bash
# Restarts /lab/bin/keepalive.sh if it is not running. The keepalive died silently at 02:35 and the sandbox
# idled for 2.5h; this watchdog closes that failure mode.
set -u
INTERVAL=${INTERVAL:-60}
LOG=/lab/state/keepalive-watch.log
while true; do
  if ! pgrep -f "/lab/bin/keepalive.sh" >/dev/null 2>&1; then
    printf '%s watchdog: keepalive missing -> restart\n' "$(date -u +%FT%TZ)" >>"$LOG"
    rm -f /lab/state/keepalive.pid
    nohup /lab/bin/keepalive.sh >>/lab/state/keepalive.log 2>&1 &
  fi
  sleep "$INTERVAL"
done
