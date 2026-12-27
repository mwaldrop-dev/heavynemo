#!/bin/bash
# Fill the demo's tables. Starts HeavyDB on port 6294 for this if nothing listens there, and stops it again.
# Usage: 10-prepare-demo.sh [--keep-buildings]
set -euo pipefail
cd "$(dirname "$0")/demo"
ROOT=/opt/geonemo-search
mine=
if ! ss -ltnH "sport = :6294" | grep -q .; then
  setsid bash "/mnt/c/HeavyNemo Project/scripts/heavydb-cugeo/pr1115/run-server.sh" > $ROOT/logs/prepare-heavydb.log 2>&1 < /dev/null &
  mine=$!; trap 'kill -TERM $mine; wait $mine || true' EXIT
  for i in $(seq 120); do ss -ltnH "sport = :6294" | grep -q . && ss -ltnH "sport = :6299" | grep -q . && break; sleep 0.5; done
  sleep 1
fi
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=8 $ROOT/venv/bin/python prepare.py $ROOT/data/variant-128-64/vectors/sentinel2 1 "$@"
