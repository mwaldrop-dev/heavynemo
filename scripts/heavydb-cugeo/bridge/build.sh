#!/bin/bash
# Builds libcugeo_bridge.so and its test in /opt/heavydb-cugeo/bridge (WSL Ubuntu-24.04).
# Usage: build.sh [test]     "test" also runs the small check on the GPU.
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
SDK=/opt/cugeo/build/cugeo-geometry-cuda-sdk
OUT=/opt/heavydb-cugeo/bridge
source /opt/cugeo/env.sh >/dev/null 2>&1 || true
CUDART=$(find /opt/cugeo -name 'libcudart.so.13' -not -path '*/pkgs/*' 2>/dev/null | head -1)
CUDA_INC=$(dirname "$(find /opt/cugeo -name cuda_runtime_api.h -not -path '*/pkgs/*' 2>/dev/null | head -1)")
mkdir -p $OUT
/usr/bin/g++ -std=c++17 -O2 -fPIC -shared -Wall -Wextra -I$SDK/include -I"$CUDA_INC" \
  "$HERE/cugeo_bridge.cpp" -o $OUT/libcugeo_bridge.so \
  -L$SDK/lib -lcugeo_geometry_cuda -L/usr/lib/wsl/lib -lcuda \
  -Wl,-rpath,$SDK/lib -Wl,-rpath,"$(dirname "$CUDART")" -Wl,-rpath-link,"$(dirname "$CUDART")" -Wl,--disable-new-dtags
/usr/bin/g++ -std=c++17 -O2 "$HERE/bridge_test.cpp" -o $OUT/bridge_test -ldl
echo "BRIDGE_OK (CUDA runtime $CUDART)"
[ "$1" = test ] && env -u LD_LIBRARY_PATH $OUT/bridge_test $OUT/libcugeo_bridge.so
