#!/bin/bash
# USES THE GPU. Fingerprint tiles of the scene and draw the 15 closest matches to Port Newark.
# Usage: 04-embed.sh small|full
set -euo pipefail
ROOT=/opt/geonemo-search
HERE="$(cd "$(dirname "$0")" && pwd)"
SAFE=$(ls -d $ROOT/data/scenes/*.SAFE)
case "${1:?small or full}" in
  small) BOX=(--bbox=-74.20,40.65,-74.10,40.72); CHECK=1 ;;      # about 40 tiles around Port Newark
  full)  BOX=(); CHECK=0 ;;
  *) echo "small or full"; exit 2 ;;
esac
OUT=$ROOT/data/run-$1-$(date +%Y%m%d-%H%M%S)
mkdir -p $OUT/vectors
export HF_HOME=$ROOT/cache/huggingface HF_HUB_OFFLINE=1 PYTHONDONTWRITEBYTECODE=1 CHECK_CONVERSION=$CHECK
# The toolkit folder supplies libcudart for cuGeo; the codec comes with the wheel.
export LD_LIBRARY_PATH=$ROOT/cuda/lib64:/usr/lib/wsl/lib
PY=$ROOT/pipeline/.venv/bin/python
cd $OUT
$PY "$HERE/embed.py" $OUT/embed.json "$SAFE" --size 128 --run-mode inprocess --clay-batch-size 16 \
  --db-uri $OUT/vectors --table sentinel2 "${BOX[@]}" 2>&1 | tee $OUT/embed.log
/opt/cugeo/venv/bin/python "$HERE/nearest.py" $OUT/vectors/sentinel2 $OUT/matches.json | tee $OUT/matches.txt
CUPY_GPU_MEMORY_LIMIT=2147483648 $PY $ROOT/src/GeoNeMo/packs/sentinel/examples/similar-chips/render_matches.py \
  $OUT/matches.json $ROOT/data/scenes $OUT/matches.png
echo "Results: $OUT"
