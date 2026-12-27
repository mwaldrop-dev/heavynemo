#!/bin/bash
# bench.sh [ROWS|all ...]   time everything with and without cuGeo, next to the laptop's times
# bench.sh batches          all 9.6 million buildings, cuGeo only, with bigger and bigger batches (restarts HeavyDB each time)
source "$(dirname "$0")/env.sh"
if [ "$1" = batches ]; then
  for rows in 250000 1000000 4000000; do
    echo "== batches of $rows rows"
    export CUGEO_BATCH_ROWS=$rows
    "$KIT/server.sh" restart && ONLY=cugeo LABEL="batch-$rows" "$PY" "$KIT/bench.py" all || exit 1
  done
  unset CUGEO_BATCH_ROWS
  exec "$KIT/server.sh" restart
fi
"$KIT/server.sh" start && exec "$PY" "$KIT/bench.py" "$@"
