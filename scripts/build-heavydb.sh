#!/bin/bash
# Configure and compile HeavyDB (Release, CUDA) in WSL2 Ubuntu 22.04, run as root.
# Usage: build-heavydb.sh [configure|build|all] [jobs]   Rerunning continues an interrupted build.
set -e -o pipefail
B=/opt/heavydb-build
WHAT=${1:-all}; JOBS=${2:-14}
export PATH=/usr/local/cuda/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
set +u; source /usr/local/mapd-deps/mapd-deps.sh
mkdir -p $B/build && cd $B/build

if [ "$WHAT" != build ]; then
  # Immerse/HeavyIQ: these options download prebuilt binaries from builds.mapd.com, which does not respond.
  cmake ../heavydb \
    -DCMAKE_BUILD_TYPE=Release -DENABLE_CUDA=ON -DPREFER_STATIC_LIBS=ON \
    -DENABLE_ONLY_ONE_ARCH=ON -DENABLE_TESTS=OFF \
    -DMAPD_IMMERSE_DOWNLOAD=OFF -DHEAVYIQ_DOWNLOAD=OFF \
    2>&1 | tee $B/logs/cmake-configure.log
  echo "--- check"
  grep -E 'CUDA Architectures|ignored because' $B/logs/cmake-configure.log
  grep -E '^(ENABLE_CUDA|CMAKE_CUDA_COMPILER|CMAKE_BUILD_TYPE|ENABLE_ONLY_ONE_ARCH|ENABLE_RENDERING)[:]' CMakeCache.txt
  echo CONFIGURE_OK
fi
if [ "$WHAT" != configure ]; then
  make -j"$JOBS" > $B/logs/make.log 2>&1 || {
    echo "MAKE_FAILED"; grep -nE 'error:|Error [0-9]|undefined reference|Killed' $B/logs/make.log | head -30; exit 1; }
  ls -la bin/heavydb bin/initheavy bin/heavysql
  echo BUILD_OK
fi
