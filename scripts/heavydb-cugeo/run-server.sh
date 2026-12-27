#!/bin/bash
# Run the HeavyDB fork with cuGeo in the foreground (WSL Ubuntu-24.04, root). Ctrl+C stops it.
# Its own data directory and ports, so it can run beside the normal HeavyDB (6274/6278/6279).
# HeavyDB's own GPU buffers are held to 2 GB and cuGeo to 4 GB: both servers share one 16 GB GPU.
B=/opt/heavydb-cugeo
export PATH=/usr/local/cuda-12.9/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
source /usr/local/mapd-deps/mapd-deps.sh
export HEAVYDB_CUGEO_BRIDGE=$B/bridge/libcugeo_bridge.so
export HEAVYDB_CUGEO_DEVICE_BYTES=${HEAVYDB_CUGEO_DEVICE_BYTES:-4294967296}   # never above 8.8 GB: 12.5 GB hung the GPU
cd $B/build || exit 1
[ -d $B/data/catalogs ] || { mkdir -p $B/data; ./bin/initheavy --data $B/data || exit 1; }
echo "HeavyDB with cuGeo on localhost:6284 (SQL client) and localhost:6288 (HTTP). Ctrl+C to stop."
exec ./bin/heavydb --data $B/data --port 6284 --http-port 6288 --http-binary-port 6286 --calcite-port 6289 \
  --gpu-buffer-mem-bytes 2147483648 "$@"
