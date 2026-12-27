#!/bin/bash
# Resumable build of HeavyDB's static dependencies on Ubuntu 22.04 (WSL2), run as root.
# Same functions, versions, flags and settings as scripts/mapd-deps-ubuntu.sh --static, with two changes:
#   - each component runs in its own work folder and leaves a stamp, so a rerun resumes at the failure
#   - independent components run in parallel lanes
# Rerun one component: rm /opt/heavydb-build/stamps/<name>
set -e
B=/opt/heavydb-build
SRC=$B/heavydb/scripts
mkdir -p $B/{stamps,logs,work,cache}

# Clean PATH: the Windows PATH that WSL appends contains spaces and breaks some builds.
export PATH=/usr/local/cuda/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
export DEBIAN_FRONTEND=noninteractive

# --- settings copied from mapd-deps-ubuntu.sh (--static) ---
CACHE=$B/cache; TSAN=false; NOCUDA=false; LIBRARY_TYPE=static
ARCH=$(uname -m); SUFFIX=$(date +%Y%m%d); PREFIX=/usr/local/mapd-deps
CMAKE_BUILD_TYPE=Release; BUILD_SHARED_LIBS=off; CFLAGS=-fPIC; CXXFLAGS=-fPIC
CMAKE_POSITION_INDEPENDENT_CODE=on; CONFIGURE_OPTS="--enable-static --disable-shared"
SCRIPTS_DIR=$SRC
GIT_COMMIT=$(git -C $B/heavydb rev-parse HEAD)
NPROC=20
source $SRC/common-functions.sh
mkdir -p $PREFIX
export PKG_CONFIG_PATH=$PREFIX/lib/pkgconfig:$PREFIX/lib64/pkgconfig:$PKG_CONFIG_PATH
export PATH=$PREFIX/bin:$PREFIX/include:$PATH
export LD_LIBRARY_PATH=$PREFIX/lib64:$PREFIX/lib:$LD_LIBRARY_PATH
command -v nvcc >/dev/null || { echo "nvcc not on PATH"; exit 1; }

step() {  # step <name> <command...>
  local name=$1; shift
  [ -e $B/stamps/$name ] && { echo "skip $name"; return 0; }
  local wd=$B/work/$name t0=$SECONDS rc
  rm -rf "$wd"; mkdir -p "$wd"; cp $SRC/*.patch "$wd"/
  echo "$(date +%T) start $name (-j$NPROC)"
  set +e
  ( set -ex; cd "$wd"; "$@" ) > $B/logs/dep-$name.log 2>&1
  rc=$?
  set -e
  if [ $rc -ne 0 ]; then
    echo "$(date +%T) FAILED $name rc=$rc, log $B/logs/dep-$name.log"; tail -25 $B/logs/dep-$name.log
    return $rc
  fi
  touch $B/stamps/$name
  echo "$(date +%T) done  $name $((SECONDS-t0))s"
}

boost_checked() {   # upstream ignores b2 failures, so check the result
  install_boost
  ls $PREFIX/lib/libboost_{filesystem,system,program_options,regex,thread,log}.a
}
libarchive() {
  CFLAGS="$CFLAGS" download_make_install https://libarchive.org/downloads/libarchive-3.8.7.tar.gz libarchive-3.8.7.tar.gz "" "$CONFIGURE_OPTS --without-nettle"
}
curl_lib() {
  download_make_install https://curl.se/download/curl-8.24.0.tar.xz curl-8.24.0.tar.xz "" "--disable-ldap --disable-ldaps --with-openssl --without-libpsl --without-libidn2"
}
iodbc() {
  CFLAGS="-fPIC" CXXFLAGS="-fPIC" download_make_install https://sourceforge.net/projects/iodbc/files/iodbc/3.52.16/libiodbc-3.52.16.tar.gz/download libiodbc-3.52.16.tar.gz
}

# --- base tools, needed by every lane ---
step mold install_mold
step maven install_maven
step openssl install_openssl
step cmake install_cmake
step ninja install_ninja

lane_llvm() { NPROC=10; step llvm install_llvm; step iwyu install_iwyu; }
lane_accel() { NPROC=4; step tbb install_tbb; step onedal install_onedal; step vulkan install_vulkan; step glm install_glm; }
lane_main() {
  local s
  for s in "openldap install_openldap2" "boost boost_checked" "xz install_xz" "libarchive libarchive" \
           "uriparser install_uriparser" "curl curl_lib" "cpr install_cpr" "png install_png" "blosc install_blosc" \
           "zstd install_zstd" "sqlite3 install_sqlite3" "gdal_pdal install_gdal_and_pdal" "geos install_geos" \
           "awscpp install_awscpp" "thrift install_thrift" "iodbc iodbc" "lz4 install_lz4" "arrow install_arrow" \
           "rdkafka install_rdkafka" "abseil install_abseil" "opensaml install_opensaml" "h3 install_h3"; do
    # take over the idle cores once LLVM is finished
    NPROC=6; [ -e $B/stamps/llvm ] && NPROC=14
    export BOOST_ROOT=$PREFIX/include
    step $s
  done
}

lane_llvm & p1=$!
lane_accel & p2=$!
lane_main & p3=$!
rc=0
wait $p1 || { echo "lane llvm failed"; rc=1; }
wait $p2 || { echo "lane accel failed"; rc=1; }
wait $p3 || { echo "lane main failed"; rc=1; }
[ $rc -eq 0 ] || { echo DEPS_FAILED; exit 1; }

generate_deps_version_file
generate_mapd_deps_sh "$PREFIX"
install_profile_entry "$PREFIX"
echo DEPS_OK
