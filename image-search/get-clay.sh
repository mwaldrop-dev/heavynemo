#!/bin/bash
# Download the Clay v1.5 checkpoint at the revision GeoNeMo pins and check its SHA-256. No GPU.
set -euo pipefail
ROOT=/opt/geonemo-search
export HF_HOME=$ROOT/cache/huggingface CUDA_VISIBLE_DEVICES="" PYTHONDONTWRITEBYTECODE=1
cd $ROOT
nice -n 10 pipeline/.venv/bin/python - <<'EOF'
import os, time
from cugeo.pipeline.clay_embed import CLAY_HF_REPO, CLAY_HF_FILE, _checkpoint_path
t = time.time()
p = _checkpoint_path(CLAY_HF_REPO, CLAY_HF_FILE)     # downloads, then refuses a wrong checksum
print(f"{p}: {os.path.getsize(p) / 1e9:.2f} GB, checksum right, {time.time() - t:.0f} s")
EOF
