#!/bin/bash
# Start or stop the kit's HeavyDB.   server.sh start|stop|restart     (server.sh limit: most MiB all programs may use)
# Refuses to start when other programs leave too little GPU memory, and ends HeavyDB if the card gets too full.
# Settings: CUGEO_GB (cuGeo's GPU memory), CUGEO_BATCH_ROWS (most rows sent to the GPU at once), GPU (which card).
source "$(dirname "$0")/env.sh"
PID=$KIT/heavydb.pid
used() { nvidia-smi -i "${GPU:-0}" --query-gpu=memory.used --format=csv,noheader,nounits; }
sizes() {  # sets total, gb, buffer and most
  total=$(nvidia-smi -i "${GPU:-0}" --query-gpu=memory.total --format=csv,noheader,nounits)
  # Half the card for cuGeo and a quarter for HeavyDB's tables. A 16 GB laptop hung when cuGeo had 12.5 GB, so small cards get less.
  # `most` is the memory all programs may use together: 90% of the card, or 8000 MiB on small ones.
  if [ "$total" -lt 20000 ]; then gb=2 buffer=2 most=8000; else gb=$((total / 2048)) buffer=$((total / 4096)) most=$((total * 9 / 10)); fi
}
up() { [ -f "$PID" ] && kill -0 "$(cat "$PID")" 2> /dev/null; }

stop_server() {
  up || { rm -f "$PID"; return 0; }
  kill "$(cat "$PID")"
  for _ in $(seq 60); do up || break; sleep 0.5; done
  up && { echo "HeavyDB did not stop (process $(cat "$PID"))"; exit 1; }
  rm -f "$PID"
}

start_server() {
  up && { echo "HeavyDB is already running"; return 0; }
  [ ! -f "$KIT/guard.log" ] || { echo "Last time: $(cat "$KIT/guard.log")"; rm "$KIT/guard.log"; }
  ss -ltn | grep -q ':6294 ' && { echo "port 6294 is used by another program"; exit 1; }
  local total gb buffer most now
  sizes
  gb=${CUGEO_GB:-$gb}
  [ $((gb * 1024 * 100)) -le $((total * 55)) ] || { echo "refused: cuGeo may have at most 55% of the GPU's memory"; exit 1; }
  now=$(used)
  [[ "$now" =~ ^[0-9]+$ ]] || { echo "cannot read the GPU's memory use, so HeavyDB is not started"; exit 1; }
  [ $((now + (gb + buffer) * 1024)) -le "$most" ] || {
    echo "Not started: other programs use $now MiB of the GPU, HeavyDB and cuGeo may need $(((gb + buffer) * 1024)), and the limit for all is $most."
    echo "Close the other GPU program, or lower CUGEO_GB."; exit 1; }
  export CUGEO_OWNED_DEVICE_BYTES=$((gb << 30)) CUGEO_CUDA_LIBRARY=$KIT/cugeo/libcugeo_geometry_cuda.so
  LD_LIBRARY_PATH=$KIT/heavydb/geos${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH} setsid nohup "$KIT/heavydb/bin/heavydb" --data "$DB_DIR" --port 6294 --http-port 6298 --http-binary-port 6296 --calcite-port 6299 \
    --gpu-buffer-mem-bytes $((buffer << 30)) --allowed-import-paths '["/"]' > "$KIT/server.log" 2>&1 < /dev/null &
  echo $! > "$PID"; echo $CUGEO_OWNED_DEVICE_BYTES > "$KIT/cugeo-bytes"
  setsid nohup bash "$KIT/server.sh" guard "$(cat "$PID")" "$most" > /dev/null 2>&1 < /dev/null &
  for _ in $(seq 120); do
    up || { tail -20 "$KIT/server.log"; echo "HeavyDB stopped while starting"; exit 1; }
    ss -ltn | grep -q ':6294 ' && ss -ltn | grep -q ':6299 ' && { sleep 2; echo "HeavyDB is up on port 6294; cuGeo may use $gb GB"; return 0; }
    sleep 1
  done
  echo "HeavyDB did not come up; see $KIT/server.log"; exit 1
}

guard() {  # process id, most MiB in use; runs until that process ends
  local now
  while kill -0 "$1" 2> /dev/null; do
    now=$(used)
    if [[ "$now" =~ ^[0-9]+$ ]] && [ "$now" -gt "$2" ]; then
      kill -KILL "$1"
      echo "HeavyDB was stopped because all programs together used $now MiB of GPU memory, over the limit of $2." > "$KIT/guard.log"
      return
    fi
    sleep 0.5
  done
}

case "$1" in
  guard) guard "$2" "$3" ;;
  limit) sizes; echo "$most" ;;
  start) start_server ;;
  stop) stop_server ;;
  restart) stop_server; start_server ;;
  *) echo "Usage: server.sh start|stop|restart"; exit 1 ;;
esac
