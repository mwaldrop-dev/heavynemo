#!/bin/bash
# WSL Ubuntu-24.04, root. Starts the combined HeavyDB on 6294 if it is not up, then the demo page. Ctrl+C stops what it started.
D="$(cd "$(dirname "$0")" && pwd)"; B=/opt/heavydb-cugeo-pr1115
source "$D/../../../image-search/demo/gpu-room.sh"  # refuses to start, or ends our HeavyDB, when the GPU gets too full
if ! ss -ltn | grep -q :6294; then
  room_to_start || exit 1
  pgrep -x heavydb > /dev/null || rm -f $B/data/heavydb_pid.lck
  bash "$D/../pr1115/run-server.sh" > $B/logs/server.out 2>&1 &
  srv=$!; trap "kill $srv 2>/dev/null" EXIT
  room_guard $srv &
  echo "Starting HeavyDB..."
  for i in $(seq 60); do ss -ltn | grep -q :6294 && ss -ltn | grep -q :6299 && break; sleep 1; done
  sleep 2
fi
/opt/cugeo/venv/bin/python "$D/demo.py"
