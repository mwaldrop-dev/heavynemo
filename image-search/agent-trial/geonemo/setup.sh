#!/bin/bash
# Everything GeoNeMo needs, in /opt/geonemo-trial only. No Docker, no system packages. Prints how long each part took.
set -uo pipefail
T=/opt/geonemo-trial; mkdir -p $T/logs
export UV_CACHE_DIR=$T/cache/uv UV_PYTHON_INSTALL_DIR=$T/python MAMBA_ROOT_PREFIX=$T/mamba PATH=/opt/cugeo/tools/bin:$PATH
s=$(date +%s)
[ -d $T/GeoNeMo ] || git clone -q --no-hardlinks /opt/geonemo-search/src/GeoNeMo $T/GeoNeMo
cd $T/GeoNeMo && git checkout -q d7d7f93cc6d8f9fb28ed6e3d832c229bd32e9d81 && git log -1 --format='%h %cd'
echo "clone $(( $(date +%s) - s )) s"
( a=$(date +%s); micromamba create -y -q -p $T/pg -c conda-forge postgresql=16 postgis=3.4 > $T/logs/pg-install.log 2>&1; echo "postgres install: exit $?, $(( $(date +%s) - a )) s" ) &
( a=$(date +%s); uv sync --locked --all-packages --extra dev --python 3.12 > $T/logs/uv-sync.log 2>&1; echo "uv sync: exit $?, $(( $(date +%s) - a )) s"; tail -3 $T/logs/uv-sync.log ) &
wait
sh ci/prepare-public-skills.sh
$T/pg/bin/postgres --version; ls $T/pg/share/extension/postgis.control $T/pg/share/postgresql/extension/postgis.control 2>/dev/null
.venv/bin/geonemo-services --help | head -30
du -sh $T/GeoNeMo $T/pg $T/cache; echo "all $(( $(date +%s) - s )) s"
