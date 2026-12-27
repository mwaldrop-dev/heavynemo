#!/bin/bash
# Test the loader, the checker and the match list on 1,000 made-up tiles. No GPU, no HeavyDB server.
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1 CUDA_VISIBLE_DEVICES=""
PY=/opt/cugeo/venv/bin/python
D=/opt/geonemo-search/data
SAFE=$(ls -d $D/scenes/*.SAFE)
W=$(mktemp -d $D/offline-test.XXXX)
$PY make_synthetic.py "$SAFE" "$W/store" 1000
$PY load_tiles.py "$W/store" imagery --dry-run "$W/rows.arrow"
$PY test_offline.py "$W/store" "$W/rows.arrow"
# nearest.py must find tile 500 when asked for a spot 300 m from its centre
read -r LAT LON < <($PY -c "
from tiles import read_store
t, _ = read_store('$W/store')
print(t['center_lat'][500].as_py() + 0.0027, t['center_lon'][500].as_py())")
$PY nearest.py "$W/store" "$W/matches.json" --lat "$LAT" --lon="$LON" --k 3 | tee "$W/nearest.txt"
grep -q '^tile 500 covers' "$W/nearest.txt" && echo "nearest: ok"
