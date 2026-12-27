#!/bin/bash
# Fetch the kit from this repository's GitHub release, check it and unpack it into the current folder.
# Usage: get-kit.sh [RELEASE_TAG]      default: the newest release. Needs the GitHub command line tool "gh", signed in.
set -e -o pipefail
cd "${KIT_TO:-$PWD}"
REPO=${KIT_REPO:-$(cd "$(dirname "$0")" && gh repo view --json nameWithOwner -q .nameWithOwner)}
[ ! -e heavydb-cugeo-kit ] || { echo "there is already a heavydb-cugeo-kit folder in $PWD: move it away first"; exit 1; }
[ "$(df -Pk . | awk 'NR==2 {print $4}')" -gt 35000000 ] || { echo "needs about 35 GB of free disk here"; exit 1; }
mkdir -p kit-download
gh release download ${1:+"$1"} -R "$REPO" -D kit-download --clobber -p 'heavydb-cugeo-kit.tar.gz.*'
cd kit-download && sha256sum -c heavydb-cugeo-kit.tar.gz.parts.sha256 && cd ..
cat kit-download/heavydb-cugeo-kit.tar.gz.part-* | tar -xz
rm -r kit-download
echo "ready: cd $PWD/heavydb-cugeo-kit && sudo ./setup.sh"
