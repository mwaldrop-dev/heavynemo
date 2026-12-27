#!/bin/bash
# Run a command while the demo HeavyDB (port 6294) is up: with-server.sh COMMAND...
# Uses the server if one is running, and then leaves it alone. Otherwise starts it and stops it afterwards, unless the
# demo page was started meanwhile; then it stays up, and stop-demo.ps1 stops it.
set -uo pipefail
R=/opt/geonemo-search/demo-run; mkdir -p $R
source "$(cd "$(dirname "$0")" && pwd)/../demo/gpu-room.sh"
listening() { ss -ltnH "sport = :$1" | grep -q .; }
if listening 6294; then exec "$@"; fi
if pgrep -f 'image-search/embed.py' >/dev/null; then echo "The image model is using the GPU. Try again when it is done."; exit 1; fi
room_to_start || exit 1
setsid bash "/mnt/c/HeavyNemo Project/scripts/heavydb-cugeo/pr1115/run-server.sh" > $R/heavydb.log 2>&1 < /dev/null &
P=$!; echo $P > $R/heavydb.pid
room_guard $P 0 &
stop() {
  if listening 8770; then echo "The demo page is open, so HeavyDB stays up for it."; return; fi
  [ "$(cat $R/heavydb.pid 2>/dev/null)" = "$P" ] || return
  rm -f $R/heavydb.pid; kill -TERM $P 2>/dev/null; for i in $(seq 40); do kill -0 $P 2>/dev/null || break; sleep 0.5; done
  echo "HeavyDB on port 6294 stopped"
}
trap stop EXIT
for i in $(seq 120); do listening 6294 && listening 6299 && break; kill -0 $P 2>/dev/null || break; sleep 0.5; done
listening 6294 || { echo "HeavyDB did not start:"; tail -5 $R/heavydb.log; exit 1; }
sleep 1
"$@"
