#!/bin/bash
# Set up the kit on a GPU machine: check it, install the few packages needed, load the data. Run as root.
# Usage: setup.sh [ROWS ...]      default: 100000 1000000 4000000 all
# Safe to run again. A size that is already loaded is skipped.
set -e -o pipefail
source "$(dirname "$0")/env.sh"
sizes=("$@"); [ ${#sizes[@]} -gt 0 ] || sizes=(100000 1000000 4000000 all)
stop() { echo "STOP: $*"; exit 1; }

# --- can this machine run it?
[ "$(id -u)" = 0 ] || stop "run as root"
[ "$(uname -m)" = x86_64 ] || stop "the programs in the kit are for x86-64; this is $(uname -m) (Grace machines need a build from source)"
glibc=$(ldd --version | awk 'NR==1{print $NF}')
[ "$(printf '%s\n' 2.38 "$glibc" | sort -V | head -1)" = 2.38 ] || stop "glibc $glibc is too old; cuGeo needs 2.38 (Ubuntu 24.04 or newer)"
command -v nvidia-smi > /dev/null || stop "no NVIDIA driver found"
IFS=, read -r name mem driver cc < <(nvidia-smi -i "${GPU:-0}" --query-gpu=name,memory.total,driver_version,compute_cap --format=csv,noheader,nounits)
[ "${driver%%.*}" -ge 580 ] || stop "driver $driver is too old; CUDA 13 needs 580 or newer"
[ "$(printf '%s\n' 8.9 "$(echo $cc)" | sort -V | head -1)" = 8.9 ] || stop "$name is older than the programs in the kit support (Ada, Hopper, Blackwell or newer)"
ram=$(awk '/MemTotal/{print int($2/1048576)}' /proc/meminfo)
echo "GPU: $name,$mem MiB, driver$driver. CPU threads: $(nproc). Memory: $ram GB."
[ "$ram" -ge 40 ] || echo "Note: all 9.6 million buildings were tested with 47 GB of memory. With less, use: setup.sh 100000 1000000"

# --- packages
export DEBIAN_FRONTEND=noninteractive
command -v java > /dev/null || { apt-get update -q; apt-get install -y -q openjdk-21-jre-headless; }
if [ ! -x "$PY" ]; then
  # The compiler is for the thrift package's fast reader; without it the client is much slower.
  dpkg -s python3-venv python3-dev build-essential > /dev/null 2>&1 ||
    { apt-get update -q; apt-get install -y -q python3-venv python3-dev build-essential; }
  python3 -m venv "$KIT/venv"
fi
"$PY" -m pip install -q -r "$KIT/requirements.txt"

# --- database and data
if [ ! -e "$DB_DIR/kit-ready" ]; then
  [ -z "$(ls -A "$DB_DIR" 2> /dev/null)" ] || stop "$DB_DIR is left from a setup that failed, or is not the kit's. Look at it, then remove it or set DB_DIR"
  mkdir -p "$DB_DIR"
  "$KIT/heavydb/bin/initheavy" --data "$DB_DIR" > "$KIT/initheavy.log" 2>&1 || { tail -20 "$KIT/initheavy.log"; exit 1; }
  touch "$DB_DIR/kit-ready"
fi
"$KIT/server.sh" start
"$PY" "$KIT/load.py" "$KIT/data" "${sizes[@]}"
echo "SETUP_OK. Next: ./check.sh, then ./bench.sh or ./demo.sh"
