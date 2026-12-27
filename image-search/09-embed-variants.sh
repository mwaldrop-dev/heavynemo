#!/bin/bash
# USES THE GPU. Fingerprints for the sharpening test: 1.28 km tiles every 640 m, and 640 m tiles. One after the other.
set -euo pipefail
ROOT=/opt/geonemo-search
HERE="$(cd "$(dirname "$0")" && pwd)"
SAFE=$(ls -d $ROOT/data/scenes/*.SAFE)
export HF_HOME=$ROOT/cache/huggingface HF_HUB_OFFLINE=1 PYTHONDONTWRITEBYTECODE=1 TORCH_GB=${TORCH_GB:-2.0}
export LD_LIBRARY_PATH=$ROOT/cuda/lib64:/usr/lib/wsl/lib
for v in "64 64" "128 64"; do
  set -- $v
  OUT=$ROOT/data/variant-$1-$2
  [ -f $OUT/embed.json ] && continue
  mkdir -p $OUT/vectors; cd $OUT
  $ROOT/pipeline/.venv/bin/python "$HERE/embed.py" $OUT/embed.json "$SAFE" --size $1 --stride $2 --run-mode inprocess \
    --clay-batch-size $([ $1 = 64 ] && echo 64 || echo 16) --db-uri $OUT/vectors --table sentinel2 > embed.log 2>&1 || { tail -5 embed.log; exit 1; }
  tail -1 embed.log
done