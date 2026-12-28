#!/bin/bash
# run.sh all, or steps by name in this order: tiles maps geometry towns plan photos results train august change
# Optional: naip. Every step reads what the ones before it wrote, so a step can be run again on its own.
set -euo pipefail
cd "$(dirname "$0")"; set -a; . ./settings.env; set +a
export PYTHONDONTWRITEBYTECODE=1; P="${PYTHON:-$PWD/venv/bin/python}"; S="$PWD/scripts"; W="${COAST_DATA:-$PWD/work}"
[ $# -gt 0 ] || { sed -n 2,3p "$0"; exit 1; }
[ "$1" != all ] || set -- tiles maps geometry towns plan photos results train august change
for step in "$@"; do
  echo "== $step"
  case "$step" in
    tiles)    "$P" "$S/tiles_list.py"; "$P" "$S/tiles_headers.py" ;;
    maps)     "$P" "$S/overture.py" buildings; "$P" "$S/overture.py" segment; "$P" "$S/prep.py" ;;
    geometry) "$P" "$S/geo_cpu.py"
              if [ -n "$CUGEO_PYTHON" ]; then "$CUGEO_PYTHON" "$S/geo_gpu.py"; "$P" "$S/geo_cmp.py"; else echo "CUGEO_PYTHON is not set: using the CPU answer"; fi ;;
    towns)    "$P" "$S/check_towns.py" ;;
    plan)     "$P" "$S/plan.py" ;;
    photos)   # fetch and score side by side; the scorer stops when the fetch says it is done
              rm -f "$W/crops3/DONE.json"
              "$P" "$S/fetch.py" $COAST_SMALL & F=$!
              "$P" "$S/score.py" & G=$!
              trap 'kill $F $G 2>/dev/null || true' EXIT
              wait $F || { echo "the fetch stopped; run this step again, it goes on where it was"; exit 1; }
              wait $G; trap - EXIT ;;
    results)  "$P" "$S/seeing.py"; "$P" "$S/finish.py" ;;
    train)    "$P" "$S/train.py" new_again sample1 sample2 ;;
    august)   "$P" "$S/august_fetch.py"; "$P" "$S/features.py" "$W/data/aug.npz" "$W/data/aug_feat.npz" ;;
    change)   "$P" "$S/change.py" ;;
    naip)     "$P" "$S/before_naip.py"; "$P" "$S/features.py" "$W/data/before_labelled.npz" "$W/data/before_labelled_feat.npz"; "$P" "$S/before_test.py" ;;
    *)        echo "unknown step: $step"; exit 1 ;;
  esac
done
