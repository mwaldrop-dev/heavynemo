#!/bin/bash
# A small Python environment for the tests and the demo page, and the scene as a plain picture (short GPU use).
set -euo pipefail
ROOT=/opt/geonemo-search
HERE="$(cd "$(dirname "$0")" && pwd)"
export UV_CACHE_DIR=$ROOT/cache/uv UV_PYTHON_DOWNLOADS=never PYTHONDONTWRITEBYTECODE=1
T=$(/opt/cugeo/venv/bin/python -c 'from importlib.metadata import version as v; print(v("thrift"))')
[ -d $ROOT/venv ] || /opt/cugeo/tools/bin/uv venv -q --python /usr/bin/python3.12 $ROOT/venv
/opt/cugeo/tools/bin/uv pip install -q --python $ROOT/venv/bin/python numpy pyarrow pyproj shapely pillow "thrift==$T"
$ROOT/venv/bin/python -c 'from thrift.protocol import fastbinary; print("thrift is accelerated")'
if [ ! -f $ROOT/data/scene_rgb.npy ]; then
  LD_LIBRARY_PATH=$ROOT/cuda/lib64:/usr/lib/wsl/lib CUPY_GPU_MEMORY_LIMIT=2147483648 \
    $ROOT/pipeline/.venv/bin/python "$HERE/scene_rgb.py" "$(ls -d $ROOT/data/scenes/*.SAFE)" $ROOT/data/scene_rgb.npy
fi
