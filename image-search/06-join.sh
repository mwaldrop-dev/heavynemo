#!/bin/bash
# The whole query, search plus join to 9.6 million buildings, on CPU and then GPU, for one tile. Reports any CPU fallback.
# Usage: 06-join.sh TILE_ID. The server on port 6294 must be running.
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
D=$(ls -d /opt/geonemo-search/data/run-full-* | tail -1)
LOG=/opt/heavydb-cugeo-pr1115/data/log/heavydb.INFO
/opt/cugeo/venv/bin/python join_buildings.py "$D/vectors/sentinel2" imagery --query "$1" --runs 5 --json "$D/join_cpu_$1.json"
n=$(wc -l < $LOG)
/opt/cugeo/venv/bin/python join_buildings.py "$D/vectors/sentinel2" imagery --query "$1" --runs 5 --gpu --no-check --json "$D/join_gpu_$1.json"
echo "steps that fell back to the CPU in GPU mode: $(tail -n +$((n + 1)) $LOG | grep -cE 'Retrying current query step|Failed to generate PTX' || true)"