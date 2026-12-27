#!/bin/bash
# Build Immerse (web UI) and heavy_web_server from source, without Docker.
# Follows _build_immerse/_build_webserver in heavydb/dev-tools/scripts/build-component.sh.
# Usage: build-immerse.sh [immerse|webserver|all]
set -euo pipefail
R=/opt/heavydb-build
WHAT=${1:-all}
NODE=$R/tools/node-v24.11.0-linux-x64
GO=$R/tools/go
mkdir -p "$R/tools" "$R/logs"
[ -x "$NODE/bin/node" ] || tar -xJf "$R/dl/node-v24.11.0-linux-x64.tar.xz" -C "$R/tools"
[ -x "$GO/bin/go" ] || tar -xzf "$R/dl/go1.27.5.linux-amd64.tar.gz" -C "$R/tools"

build_webserver() {
  export PATH="$GO/bin:$PATH" GOPATH=$R/tools/gopath GOCACHE=$R/tools/go-cache GOTOOLCHAIN=local
  cd "$R/webserver"
  ./scripts/build-all.sh
  ls -l build/Linux-x86_64/heavy_web_server
}

build_immerse() {
  export PATH="$NODE/bin:$PATH" NPM_CONFIG_CACHE=$R/tools/npm-cache
  export PUPPETEER_SKIP_DOWNLOAD=true PUPPETEER_SKIP_CHROMIUM_DOWNLOAD=true
  cd "$R/immerse"
  node --version; npm --version
  npm ci
  npm run deploy -- --production --branch release
  ls -l packages/
}

case $WHAT in
  webserver) build_webserver ;;
  immerse) build_immerse ;;
  all) (build_webserver); (build_immerse) ;;
  *) echo "usage: $0 [immerse|webserver|all]"; exit 2 ;;
esac
echo "BUILD_OK $WHAT"
