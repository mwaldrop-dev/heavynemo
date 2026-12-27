#!/bin/bash
# Start the look-alike demo: HeavyDB on port 6294 if nothing listens there, then the page on http://127.0.0.1:8770
# (or the port given). Remembers what it started in /opt/geonemo-search/demo-run (demo-run-PORT for another port), so that stop-demo.sh stops only that.
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT=/opt/geonemo-search; export DEMO_PORT=${1:-8770}; R=$ROOT/demo-run; [ "$DEMO_PORT" = 8770 ] || R=$R-$DEMO_PORT
mkdir -p $R $ROOT/demo-run                              # the turn lock is always in demo-run
PR="/mnt/c/HeavyNemo Project/scripts/heavydb-cugeo/pr1115/run-server.sh"
source "$HERE/gpu-room.sh"
listening() { ss -ltnH "sport = :$1" | grep -q .; }
# In a session of its own, so that closing the window cannot cut it short and leave HeavyDB running.
finish() { trap - INT TERM HUP EXIT; setsid bash "$HERE/stop-demo.sh" "$DEMO_PORT" & wait $!; }
trap 'finish; exit 0' INT TERM HUP
trap finish EXIT
if listening "$DEMO_PORT"; then echo "The page is already running: http://127.0.0.1:$DEMO_PORT"; trap - EXIT; exit 0; fi
if pgrep -f 'image-search/embed.py' >/dev/null; then echo "The image model is using the GPU. Try again when it is done."; exit 1; fi
if listening 6294; then
  echo "Using the HeavyDB already running on port 6294; it will be left running."
else
  room_to_start || { trap - EXIT; exit 1; }
  echo "Starting HeavyDB on port 6294 (log: $R/heavydb.log)..."
  setsid bash "$PR" > $R/heavydb.log 2>&1 < /dev/null &
  echo $! > $R/heavydb.pid
  room_guard "$(cat $R/heavydb.pid)" &
  for i in $(seq 120); do listening 6294 && listening 6299 && break; kill -0 "$(cat $R/heavydb.pid)" 2>/dev/null || break; sleep 0.5; done
  listening 6294 || { echo "HeavyDB did not start:"; tail -5 $R/heavydb.log; exit 1; }
  sleep 1
fi
PYTHONDONTWRITEBYTECODE=1 $ROOT/venv/bin/python "$HERE/server.py" $ROOT/data/scene_rgb.npy "$(ls -d $ROOT/data/scenes/*.SAFE)" &
echo $! > $R/page.pid
echo "Leave this window open. Ctrl+C here, or stop-demo.ps1, stops what this script started."
wait "$(cat $R/page.pid)"
