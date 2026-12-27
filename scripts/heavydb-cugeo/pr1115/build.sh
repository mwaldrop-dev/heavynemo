#!/bin/bash
# Build HeavyDB pull request 1115 (tf_cugeo_*) in its own copy. WSL Ubuntu-24.04, root.
# Usage: build.sh [configure|build|all] [jobs]     Same flags as ../build.sh.
set -e -o pipefail
B=/opt/heavydb-cugeo-pr1115
WHAT=${1:-all}; JOBS=${2:-14}
export PATH=/usr/local/cuda-12.9/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
export CC=gcc-11 CXX=g++-11 CUDAHOSTCXX=g++-11
source /usr/local/mapd-deps/mapd-deps.sh
mkdir -p $B/build $B/logs && cd $B/build
if [ "$WHAT" != build ]; then
  cmake ../heavydb \
    -DCMAKE_C_COMPILER=gcc-11 -DCMAKE_CXX_COMPILER=g++-11 \
    -DCMAKE_BUILD_TYPE=Release -DENABLE_CUDA=ON -DPREFER_STATIC_LIBS=ON \
    -DENABLE_ONLY_ONE_ARCH=ON -DENABLE_TESTS=OFF \
    -DMAPD_IMMERSE_DOWNLOAD=OFF -DHEAVYIQ_DOWNLOAD=OFF \
    > $B/logs/cmake-configure.log 2>&1 || { tail -40 $B/logs/cmake-configure.log; exit 1; }
  echo CONFIGURE_OK
fi
if [ "$WHAT" != configure ]; then
  make -j"$JOBS" > $B/logs/make.log 2>&1 || {
    echo MAKE_FAILED; grep -nE 'error:|Error [0-9]|undefined reference|Killed|cannot find' $B/logs/make.log | head -30; exit 1; }
  ls -la bin/heavydb bin/initheavy bin/heavysql
  echo BUILD_OK
fi
