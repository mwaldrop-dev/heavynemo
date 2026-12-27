# GPU memory safety, read by start-demo.sh and with-server.sh. This laptop hung at 12.5 GB; the limit is 8.8 GB in all.
# Another server can be invisible to a port check (a container, for example), but nvidia-smi counts its memory.
export CUGEO_OWNED_DEVICE_BYTES=2147483648               # cuGeo may hold 2 GB; HeavyDB's own cache is 2 GB as well
ROOM_START=4000                                          # MiB already in use at which we do not start
ROOM_STOP=8000                                           # MiB in use at which we end our own HeavyDB
gpu_used() { nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits | head -1; }

room_to_start() {
  local m; m=$(gpu_used)
  [[ "$m" =~ ^[0-9]+$ ]] || { echo "Cannot read the GPU's memory use, so HeavyDB is not started."; return 1; }
  [ "$m" -le $ROOM_START ] && return 0
  echo "Not started: other programs already use $m MiB of GPU memory, and the most allowed is $ROOM_START MiB."
  echo "Close the other GPU program (another HeavyDB, the image model, a game) and try again."
  return 1
}

room_guard() {  # process id of our HeavyDB; runs until that ends
  local m
  while kill -0 "$1" 2>/dev/null; do
    m=$(gpu_used)
    if [[ "$m" =~ ^[0-9]+$ ]] && [ "$m" -gt $ROOM_STOP ]; then
      kill -KILL "$1" 2>/dev/null
      echo "HeavyDB was stopped: all programs together used $m MiB of GPU memory, over the safe $ROOM_STOP MiB."
      return
    fi
    sleep "${2:-0.5}"
  done
}
