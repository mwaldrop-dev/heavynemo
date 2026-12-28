#!/bin/bash
# Started by start-live.ps1. Looks for room on the GPU and free ports, starts GeoNeMo's knowledge base and the page, and stops both when it ends.
# Arguments: path of the Claude command line on Windows (may be empty). Remembers what it started in $HL_DATA/run for stop-live.sh.
set -uo pipefail
export HL_DATA=${HL_DATA:-/opt/hurricane-live} HL_PORT=${HL_PORT:-8780}
HERE="$(cd "$(dirname "$0")" && pwd)"; export HL_COAST="$(dirname "$HERE")/coast-damage"
mkdir -p $HL_DATA/{run,logs,coast/data,coast/tmp,coast/out}; R=$HL_DATA/run
# Settings of the coast run's code: whole GPU 8.8 GB, this program 4 GB, stop above 85 C, 60 s rest after 105 s of work
export COAST_DATA=$HL_DATA/coast/ COAST_RESULTS=$HL_DATA/coast/out/ COAST_SCORERS="$HL_COAST/handoff/scorers" COAST_GPU_GB=8.8 COAST_TORCH_GB=4 COAST_CUGEO_GB=2 COAST_BURST=105 COAST_REST=60 COAST_MAX_C=85 COAST_DEVICE=cuda
export NVIDIA_SMI=/usr/lib/wsl/lib/nvidia-smi PYTHONDONTWRITEBYTECODE=1
export CLAY_CKPT=$(ls /opt/geonemo-search/cache/huggingface/hub/models--made-with-clay--Clay/snapshots/*/v1.5/clay-v1.5.ckpt | head -1)
case "${1:-}" in "") ;; /*) export HL_CLAUDE="$1";; *) export HL_CLAUDE="$(wslpath -u "$1")";; esac
listening() { ss -ltnH "sport = :$1" | grep -q .; }
no() { echo "Not started: $*"; exit 1; }
curl -s -m 3 http://127.0.0.1:$HL_PORT/api/status 2>/dev/null | grep -q '"app": "hurricane-live"' && { echo "The demo is already running: http://127.0.0.1:$HL_PORT"; exit 0; }
listening $HL_PORT && no "another program uses port $HL_PORT. Close it and try again."
{ listening 8770 || listening 6294 || pgrep -x heavydb > /dev/null; } && no "the satellite demo or another HeavyDB is running. Close it first (image-search/demo/stop-demo.ps1). Only one of these demos may use the GPU at a time."
pgrep -f 'image-search/embed.py|coast-damage/scripts|handoff/scripts|lisflood' > /dev/null && no "another GPU program of this project is running. Wait until it is done."
for p in 8101 55432; do listening $p && no "port $p is in use, perhaps by the GeoNeMo trial. Close that first."; done
used=$($NVIDIA_SMI --query-gpu=memory.used --format=csv,noheader,nounits | head -1)
[[ "$used" =~ ^[0-9]+$ ]] || no "the GPU's memory use can't be read."
[ "$used" -lt 600 ] || no "other programs already use $used MiB of GPU memory. Close the other GPU program and try again."
for f in $HL_DATA/coast/GPU_STOP.txt /opt/coast-damage/GPU_STOP.txt; do [ -f $f ] && no "a GPU stop is on record in $f: $(cat $f) Read it, and remove the file only when the reason is settled."; done
if [ ! -f $HL_DATA/towns/index.json ]; then echo "First start: collecting the saved photos of the towns..."; /opt/coast-damage/venv/bin/python "$HERE/prepare.py" || no "the town data could not be made."; fi

finish() { trap '' INT TERM HUP; trap - EXIT; setsid bash "$HERE/stop-live.sh" & wait $!; }
trap finish EXIT; trap 'exit 0' INT TERM HUP
rm -f $R/stack.ready; echo "Starting GeoNeMo's knowledge base..."
setsid bash "$HERE/stack.sh" > $HL_DATA/logs/stack.log 2>&1 < /dev/null & echo $! > $R/stack.pid
for i in $(seq 240); do [ -f $R/stack.ready ] && break; kill -0 "$(cat $R/stack.pid)" 2>/dev/null || break; sleep .5; done
[ -f $R/stack.ready ] || { echo "GeoNeMo did not start:"; tail -15 $HL_DATA/logs/stack.log; exit 1; }
tail -1 $HL_DATA/logs/stack.log
setsid /opt/geonemo-trial/GeoNeMo/.venv/bin/python -u "$HERE/server.py" < /dev/null & echo $! > $R/page.pid
echo "Leave this window open. Ctrl+C here, or stop-live.ps1, stops what this script started."
wait "$(cat $R/page.pid)"
