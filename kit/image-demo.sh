#!/bin/bash
# Satellite image search, with four land use questions, "How it works" and a speed test with and without cuGeo. http://localhost:8770 (DEMO_PORT changes it)
#   image-demo.sh           the page. The first run loads its tables. Ctrl+C stops the page; HeavyDB keeps running.
#   image-demo.sh prepare   only load the tables
#   image-demo.sh check     check the search, the questions, "How it works" and the speed test's behavior
#   image-demo.sh speed     run all eight speed tests, so that the page knows this machine's times
#   image-demo.sh speed clip-9634452   only that one, keeping the other times
source "$(dirname "$0")/env.sh"
set -o pipefail
D=$KIT/data/image-search; S=$KIT/image-search/demo; page=
[ $# = 0 ] || [[ $1 =~ ^(prepare|check|speed)$ ]] || { sed -n 2,7p "$0"; exit 1; }
if [ "$1" = speed ]; then "$KIT/server.sh" restart; else "$KIT/server.sh" start; fi || exit 1    # speed: with none of the memory in use yet
if [ ! -e "$DB_DIR/images-ready" ]; then
  "$PY" -c "from heavy_cugeo import HeavyDB; HeavyDB(port=6294).scalar('SELECT COUNT(*) FROM loaded9634452')" > /dev/null 2>&1 ||
    { echo "The image search needs all the buildings. Run: ./setup.sh"; exit 1; }
  OPENBLAS_NUM_THREADS=8 "$PY" "$S/prepare.py" "$D/store" 1 | tee "$KIT/image-load.log" || exit 1
  OPENBLAS_NUM_THREADS=8 "$PY" "$S/prepare_use_cases.py" "$D/store" "$D/big.npy" || exit 1
  OPENBLAS_NUM_THREADS=8 "$PY" "$KIT/image_facts.py" "$KIT/image-load.log" "$D/store" || exit 1
  touch "$DB_DIR/images-ready"
fi
[ "$1" != prepare ] || exit 0

[ $# = 0 ] || export DEMO_PORT=${DEMO_PORT:-8771}        # check and speed use a page of their own
export DEMO_PORT=${DEMO_PORT:-8770} CUGEO_OWNED_DEVICE_BYTES=$(cat "$KIT/cugeo-bytes" 2> /dev/null)
! ss -ltnH "sport = :$DEMO_PORT" | grep -q . || { echo "port $DEMO_PORT is used by another program; set DEMO_PORT"; exit 1; }
finish() { trap - INT TERM HUP EXIT; [ -z "$page" ] || { kill "$page" 2> /dev/null; wait "$page" 2> /dev/null; }; }
trap 'finish; exit 130' INT TERM HUP
trap finish EXIT

failed=0
[ "$1" != check ] || "$PY" "$S/check_demo.py" "$D/store" 1 || failed=1
"$PY" "$S/server.py" "$D/scene_rgb.npy" "$SCENE_DIR" & page=$!
[ $# -gt 0 ] || { wait "$page"; exit; }
until ss -ltnH "sport = :$DEMO_PORT" | grep -q .; do kill -0 "$page" 2> /dev/null || { echo "the page did not start"; exit 1; }; sleep 0.5; done
if [ "$1" = check ]; then
  "$PY" "$S/check_how.py" "$D/store" 1 "$DEMO_PORT" || failed=1
  "$PY" "$S/check_cases.py" "$D/store" 1 "$DEMO_PORT" || failed=1
  "$PY" "$S/check_speed.py" "$DEMO_PORT" 2 || failed=1    # cancels 4 million buildings: a fast GPU could finish less before the check looks
else
  GPU_MOST_MIB=$(($("$KIT/server.sh" limit) - 100)) "$PY" "$S/measure_speed.py" "$DEMO_PORT" "${@:2}" || failed=1
  mkdir -p "$KIT/results" && [ -f "$S/speed-facts.json" ] && cp "$S/speed-facts.json" "$KIT/results/speed-page-$(date +%Y%m%d-%H%M%S).json"
fi
exit $failed
