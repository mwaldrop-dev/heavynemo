#!/bin/bash
# Stop only what live.sh started, by the process ids it saved. Each runs in a session of its own, so its children go with it.
HERE="$(cd "$(dirname "$0")" && pwd)"; R=${HL_DATA:-/opt/hurricane-live}/run
stop() {  # file, text the process must show, name, "group" to stop its whole session
  [ -f "$R/$1" ] || return 0
  p=$(cat "$R/$1"); rm -f "$R/$1"
  if [ -r "/proc/$p/cmdline" ] && tr '\0' ' ' < "/proc/$p/cmdline" | grep -qF -- "$2"; then
    if [ "${4:-}" = group ]; then kill -TERM -- "-$p"; else kill -TERM "$p"; fi
    for i in $(seq 60); do kill -0 "$p" 2>/dev/null || break; sleep .5; done
    kill -0 "$p" 2>/dev/null && echo "$3 is still stopping" || echo "$3 stopped"
  fi
}
stop page.pid "$HERE/server.py" "The page and its GPU program" group
stop stack.pid "$HERE/stack.sh" "GeoNeMo's knowledge base"
for i in $(seq 60); do pgrep -f "$HERE/stack.sh" > /dev/null || break; sleep .5; done     # live.sh may be stopping it at the same time
rm -f "$R/stack.ready"
