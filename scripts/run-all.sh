#!/bin/bash
# Start HeavyDB and the Immerse web server, skipping whichever is already running.
# Run as root in WSL. Ctrl+C stops only what this script started.
# It must stay attached to a terminal: WSL shuts Ubuntu down when nothing is attached.
B=/opt/heavydb-build
CONF=${IMMERSE_CONF:-"/mnt/c/HeavyNemo Project/immerse-web.conf"}
WEB=$B/webserver/build/Linux-x86_64/heavy_web_server
mkdir -p $B/logs
listening() { ss -ltnH "sport = :$1" | grep -q .; }
pids=()
stop() { trap - INT TERM EXIT; [ ${#pids[@]} -gt 0 ] && kill "${pids[@]}" 2>/dev/null; wait; }
trap 'stop; exit 0' INT TERM
trap stop EXIT

if listening 6274; then
  echo "HeavyDB is already running on localhost:6274; leaving it alone."
else
  echo "Starting HeavyDB (output: $B/logs/heavydb-run.log)..."
  bash $B/run-server.sh > $B/logs/heavydb-run.log 2>&1 &
  dbpid=$!; pids+=($dbpid)
  for i in $(seq 120); do
    listening 6278 && break
    kill -0 $dbpid 2>/dev/null || { echo "HeavyDB failed to start:"; tail -20 $B/logs/heavydb-run.log; exit 1; }
    sleep 1
  done
  listening 6278 || { echo "HeavyDB did not open port 6278 within 120 s; see $B/logs/heavydb-run.log"; exit 1; }
fi

if listening 6273; then
  echo "The web server is already running on localhost:6273; leaving it alone."
else
  [ -f "$CONF" ] || { echo "Missing config file: $CONF"; exit 1; }
  echo "Starting the Immerse web server (output: $B/logs/web-run.log)..."
  "$WEB" --config "$CONF" --frontend $B/frontend/frontend-prod --backend-url http://localhost:6278 \
    --port 6273 --data $B/data --verbose > $B/logs/web-run.log 2>&1 &
  webpid=$!; pids+=($webpid)
  for i in $(seq 30); do
    listening 6273 && break
    kill -0 $webpid 2>/dev/null || { echo "The web server failed to start:"; tail -20 $B/logs/web-run.log; exit 1; }
    sleep 1
  done
  listening 6273 || { echo "The web server did not open port 6273 within 30 s; see $B/logs/web-run.log"; exit 1; }
fi

echo "Immerse: http://localhost:6273"
[ ${#pids[@]} -gt 0 ] || { echo "Nothing to start."; exit 0; }
echo "Leave this window open. Ctrl+C stops what this script started."
wait -n
echo "A server stopped. Check the logs in $B/logs."
exit 1
