#!/bin/bash
# Fetch GeoNeMo and a separate cuGeo copy at pinned commits. /opt/cugeo is not touched.
set -euo pipefail
ROOT=/opt/geonemo-search
mkdir -p $ROOT/src $ROOT/logs $ROOT/data
cd $ROOT/src
get() {
  [ -d "$1" ] || GIT_LFS_SKIP_SMUDGE=1 git clone -q "https://github.com/NVIDIA/$1"
  git -C "$1" checkout -q "$2"
  git -C "$1" log -1 --format="$1 %H %ad"
}
get GeoNeMo d7d7f93cc6d8f9fb28ed6e3d832c229bd32e9d81
get cuGeo   d0a34a048af674127f75e24915722771f4b40e98
du -sh ./*
