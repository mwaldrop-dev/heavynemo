#!/bin/bash
# Fetch the kit, check it and unpack it into the current folder.
# Usage: get-kit.sh [RELEASE_TAG]                 from this repository's GitHub release (default: the newest). Needs "gh", signed in.
#        KIT_FILES=/path/to/files get-kit.sh      from a folder that already holds the release files, for example copied from GitLab
#                                                 or shared storage: heavydb-cugeo-kit.tar.gz.part-* and heavydb-cugeo-kit.tar.gz.parts.sha256
set -e -o pipefail
cd "${KIT_TO:-$PWD}"
[ ! -e heavydb-cugeo-kit ] || { echo "there is already a heavydb-cugeo-kit folder in $PWD: move it away first"; exit 1; }
[ "$(df -Pk . | awk 'NR==2 {print $4}')" -gt 35000000 ] || { echo "needs about 35 GB of free disk here"; exit 1; }
if [ -n "$KIT_FILES" ]; then
  FILES=$(cd "$KIT_FILES" && pwd)
else
  REPO=${KIT_REPO:-$(cd "$(dirname "$0")" && gh repo view --json nameWithOwner -q .nameWithOwner)}
  FILES=$PWD/kit-download
  mkdir -p "$FILES"
  gh release download ${1:+"$1"} -R "$REPO" -D "$FILES" --clobber -p 'heavydb-cugeo-kit.tar.gz.*'
fi
(cd "$FILES" && sha256sum -c heavydb-cugeo-kit.tar.gz.parts.sha256)
cat "$FILES"/heavydb-cugeo-kit.tar.gz.part-* | tar -xz
[ -n "$KIT_FILES" ] || rm -r "$FILES"
echo "ready: cd $PWD/heavydb-cugeo-kit && sudo ./setup.sh"
