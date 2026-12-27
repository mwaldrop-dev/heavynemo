#!/bin/bash
# Stop only what start-demo.sh started, by the process ids it saved.
HERE="$(cd "$(dirname "$0")" && pwd)"; PORT=${1:-8770}
R=/opt/geonemo-search/demo-run; [ "$PORT" = 8770 ] || R=$R-$PORT
stop() {  # file, text the process must show, name
  [ -f "$R/$1" ] || return 0
  p=$(cat "$R/$1"); rm -f "$R/$1"
  if [ -r "/proc/$p/cmdline" ] && tr '\0' ' ' < "/proc/$p/cmdline" | grep -q -- "$2"; then
    kill -TERM "$p"; for i in $(seq 40); do kill -0 "$p" 2>/dev/null || break; sleep 0.5; done
    kill -0 "$p" 2>/dev/null && echo "$3 is still stopping" || echo "$3 stopped"
  fi
}
stop page.pid "$HERE/server.py" "The page"
stop heavydb.pid '--port 6294' "HeavyDB on port 6294"
