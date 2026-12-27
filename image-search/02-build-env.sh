#!/bin/bash
# Build GeoNeMo's image pipeline (cugeo-pipeline) in WSL Ubuntu-24.04, without Docker.
# Follows packs/sentinel/pipelines/images/ingest/Dockerfile. Everything is written under /opt/geonemo-search.
# Differences from the Dockerfile: CUDA toolkit 13.4 (the one cuGeo was built with, read only) instead of 13.0.2,
# and builds limited to JOBS (default 4).
set -euo pipefail
ROOT=/opt/geonemo-search
JOBS=${JOBS:-4}
TK=/opt/cugeo/build/env                          # existing CUDA 13.4 toolkit, only read
UV=/opt/cugeo/tools/bin/uv

mkdir -p $ROOT/cuda $ROOT/cache $ROOT/logs
# A folder laid out like /usr/local/cuda, because the conda toolkit is laid out differently.
ln -sfn $TK/targets/x86_64-linux/include $ROOT/cuda/include
ln -sfn $TK/targets/x86_64-linux/lib     $ROOT/cuda/lib64
ln -sfn $TK/targets/x86_64-linux/lib     $ROOT/cuda/lib
ln -sfn $TK/bin                          $ROOT/cuda/bin
# The project expects cuGeo at ../cugeo.
ln -sfn $ROOT/src/cuGeo $ROOT/cugeo
[ -d $ROOT/pipeline ] || cp -r $ROOT/src/GeoNeMo/packs/sentinel/pipelines/ingest $ROOT/pipeline

export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
export CUDA_VISIBLE_DEVICES=""                   # nothing here may use the GPU
export RUSTUP_TOOLCHAIN=1.85.1 CARGO_HOME=$ROOT/cache/cargo CARGO_BUILD_JOBS=$JOBS
export UV_PYTHON_DOWNLOADS=never UV_CACHE_DIR=$ROOT/cache/uv UV_CONCURRENT_BUILDS=1
export CUDA_HOME=$ROOT/cuda CUDACXX=$TK/bin/nvcc
export LIBRARY_PATH=$ROOT/cuda/lib64:$ROOT/cuda/lib64/stubs:/usr/lib/wsl/lib
export LD_LIBRARY_PATH=$ROOT/cuda/lib64:/usr/lib/wsl/lib
export CUGEO_PROJ_BUILD_CUDA=1 CUGEO_PROJ_CUDA_MAJOR=13

cd $ROOT/pipeline
step() { echo "== $(date +%T) $*"; }
[ -d .venv ] || $UV venv --python /usr/bin/python3.12 .venv
sdk=$(python3 -c 'import tomllib,sys; print(tomllib.load(open(sys.argv[1],"rb"))["project"]["optional-dependencies"]["nvjpeg2k"][0])' \
      $ROOT/cugeo/cugeo-raster/pyproject.toml)
step "codec SDK ($sdk) and cupy"
$UV pip install --python .venv/bin/python "$sdk" 'setuptools>=77' wheel cupy-cuda13x
step "cugeo-proj with CUDA"
nice -n 10 $UV pip install --python .venv/bin/python $ROOT/cugeo/cugeo-proj
step "lock"
export NVJPEG2K_ROOT=$ROOT/pipeline/.venv/lib/python3.12/site-packages/nvidia/nvjpeg2k CUGEO_RASTER_BUILD_NVJPEG2K=1
$UV lock --upgrade-package cugeo-proj --upgrade-package cugeo-raster
step "sync (cugeo-raster build, PyTorch, cuVS, Clay)"
nice -n 10 $UV sync --locked --no-dev --no-editable --extra raster-gpu --extra cuvs --extra clay \
  --no-build-isolation-package cugeo-raster --reinstall-package cugeo-raster
step "done"
.venv/bin/cugeo-pipeline --no-log-file --help | head -20
du -sh $ROOT/* 2>/dev/null
