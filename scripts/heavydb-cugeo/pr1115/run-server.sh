#!/bin/bash
# Run HeavyDB with pull request 1115 in the foreground (WSL Ubuntu-24.04, root). Ctrl+C stops it.
# The default program is the PR with all our work (branch pr1115-clean). HEAVYDB_BIN=heavydb-fixes has only our HeavyDB fixes, heavydb-pr none.
# Own data directory and ports, so it can run beside the normal HeavyDB (6274) and our fork (6284).
B=/opt/heavydb-cugeo-pr1115
export PATH=/usr/local/cuda-12.9/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
source /usr/local/mapd-deps/mapd-deps.sh
export CUGEO_CUDA_LIBRARY=/opt/cugeo/build/cugeo-geometry-cuda-sdk/lib/libcugeo_geometry_cuda.so
# The PR's default is 75% of free GPU memory, about 10 GB here. Never above 8.8 GB on this laptop: 12.5 GB hung the GPU.
export CUGEO_OWNED_DEVICE_BYTES=${CUGEO_OWNED_DEVICE_BYTES:-4294967296}
if [ "$CUGEO_OWNED_DEVICE_BYTES" -gt 9448928051 ]; then echo "refused: cap above 8.8 GB"; exit 1; fi
cd $B/build || exit 1
exec ./bin/${HEAVYDB_BIN:-heavydb} --data $B/data --port 6294 --http-port 6298 --http-binary-port 6296 --calcite-port 6299 \
  --gpu-buffer-mem-bytes 2147483648 --allowed-import-paths '["/"]' "$@"
