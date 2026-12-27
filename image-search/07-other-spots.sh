#!/bin/bash
# Match pictures for other spots from the newest full run. Usage: 07-other-spots.sh NAME LAT LON
# Decodes small windows on the GPU (capped at 1 GB); the image model is not loaded.
set -euo pipefail
ROOT=/opt/geonemo-search
HERE="$(cd "$(dirname "$0")" && pwd)"
D=$(ls -d $ROOT/data/run-full-* | tail -1)
export PYTHONDONTWRITEBYTECODE=1 CUPY_GPU_MEMORY_LIMIT=1073741824 LD_LIBRARY_PATH=$ROOT/cuda/lib64:/usr/lib/wsl/lib
/opt/cugeo/venv/bin/python "$HERE/nearest.py" $D/vectors/sentinel2 $D/matches-$1.json --lat="$2" --lon="$3" | tee $D/matches-$1.txt
$ROOT/pipeline/.venv/bin/python $ROOT/src/GeoNeMo/packs/sentinel/examples/similar-chips/render_matches.py \
  $D/matches-$1.json $ROOT/data/scenes "$HERE/matches-$1.png"