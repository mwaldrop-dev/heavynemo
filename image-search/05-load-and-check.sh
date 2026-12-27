#!/bin/bash
# Load the newest full run into HeavyDB (port 6294, database imagery) and check the search. The server must be running.
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
PY=/opt/cugeo/venv/bin/python
D=$(ls -d /opt/geonemo-search/data/run-full-* | tail -1)
S=$D/vectors/sentinel2
for i in $(seq 90); do ss -ltnH "sport = :6294" | grep -q . && ss -ltnH "sport = :6299" | grep -q . && break; sleep 1; done
sleep 2
$PY load_tiles.py "$S" imagery --replace
Q=$(grep -oP '^tile \K\d+' "$D/matches.txt" | head -1)
$PY check_search.py "$S" imagery --query "$Q" 100 2500 5000 7000 --json "$D/search_cpu.json"
# check_search.py uses a literal, which HeavyDB runs on the CPU even in GPU mode. This one compares forms and reads the log.
$PY gpu_variants.py "$S" imagery "$Q"
/usr/lib/wsl/lib/nvidia-smi --query-gpu=memory.used --format=csv,noheader
