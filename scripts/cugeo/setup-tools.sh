#!/bin/bash
# Install what cuGeo's build needs, in the separate Ubuntu-24.04 WSL distro. Run as root.
# The CUDA 13 toolkit is NOT installed here: cuGeo's build brings its own, inside its conda environment.
set -euo pipefail
export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin DEBIAN_FRONTEND=noninteractive
T=/opt/cugeo/tools; DL=/opt/cugeo/dl
mkdir -p $T/bin $DL

apt_part() {
  apt-get update -q
  apt-get install -y -q build-essential pkg-config curl ca-certificates bzip2 git rustup time \
    libproj-dev proj-bin proj-data libtiff-dev libsqlite3-dev libclang-dev clang python3-dev
}

# Release binaries, checked against the SHA-256 file published with each release.
uv_part() {
  cd $DL
  local b=https://github.com/astral-sh/uv/releases/latest/download f=uv-x86_64-unknown-linux-gnu.tar.gz
  curl -fsSLO $b/$f; curl -fsSLO $b/$f.sha256
  sha256sum -c $f.sha256
  mkdir -p uv && tar -xzf $f -C uv --strip-components=1 && install -m755 uv/uv uv/uvx $T/bin/
}
mamba_part() {
  cd $DL
  local b=https://github.com/mamba-org/micromamba-releases/releases/latest/download f=micromamba-linux-64
  curl -fsSLO $b/$f; curl -fsSLO $b/$f.sha256
  echo "$(cut -d' ' -f1 $f.sha256)  $f" | sha256sum -c -
  install -m755 $f $T/bin/micromamba
}

uv_part > $DL/uv.log 2>&1 & u=$!
mamba_part > $DL/mamba.log 2>&1 & m=$!
apt_part > $DL/apt.log 2>&1 || { tail -20 $DL/apt.log; exit 1; }
wait $u || { cat $DL/uv.log; exit 1; }
wait $m || { cat $DL/mamba.log; exit 1; }

cat > /opt/cugeo/env.sh <<'EOF'
# Source this before building or running cuGeo.
export PATH=/opt/cugeo/tools/bin:/root/.cargo/bin:/usr/lib/wsl/lib:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
export MAMBA_ROOT_PREFIX=/opt/cugeo/mamba CONDA=/opt/cugeo/tools/bin/micromamba
export CUGEO=/opt/cugeo/src/cugeo-geometry
export CUGEO_PREFIX=/opt/cugeo/build
export CUGEO_GEOMETRY_CUDF_LIBRARY=$CUGEO_PREFIX/cugeo-geometry-cudf-build/libcugeo_geometry_cudf.so
EOF
. /opt/cugeo/env.sh
cd $CUGEO && rustup toolchain install 1.85.1 --profile minimal -c rustfmt -c clippy >/dev/null 2>$DL/rust.log ||
  rustup run 1.85.1 cargo --version  # Ubuntu's rustup exits 1 after a good install ("not installed at ~/.cargo")
uv --version; micromamba --version; rustc --version; pkg-config --modversion proj libtiff-4
