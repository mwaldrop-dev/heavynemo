#!/bin/bash
# Benchmark real Overture buildings: run-overture.sh SIZE [SIZE ...]   (a number of buildings, or `all`)
# Layers are loaded only if missing. Get the data first with get_overture.py.
source /opt/cugeo/env.sh
cd "$(dirname "$(readlink -f "$0")")" || exit 1
PY="/opt/cugeo/venv/bin/python -u"
DATA=${OVERTURE_DIR:-/opt/cugeo/data/overture-2026-12-16-nymetro}
status=0
for size in "$@"; do
  $PY -c "from heavy_cugeo import HeavyDB; HeavyDB(db='cugeo_bench').scalar('SELECT COUNT(*) FROM pts_ny$size')" \
    >/dev/null 2>&1 || $PY load_overture.py "$DATA" "$size" || { status=1; continue; }
  $PY scale.py "ny$size" || status=1
  $PY geos_baseline.py "ny$size" || status=1
done
exit $status
