#!/bin/bash
# Test the agent tools: bash with-server.sh bash test-all.sh          (about 2 minutes)
# Starts the demo page for the comparison if it is not open, and stops only what it started.
# Watches the GPU: if all programs together pass STOP MiB, it ends the demo HeavyDB, but only one that with-server.sh started.
A="$(cd "$(dirname "$0")" && pwd)"; ROOT=/opt/geonemo-search; P=$ROOT/agent-venv/bin/python; D=$ROOT/venv/bin/python
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=8
STOP=8000; L=$(mktemp -d); bad=0; cd "$A"
phase() { echo "$1" > "$L/phase"; }
phase start
( while :; do m=$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits); echo "$(cat "$L/phase") $m" >> "$L/gpu"
  if [ "$m" -gt $STOP ] && [ -f $ROOT/demo-run/heavydb.pid ]; then
    kill -KILL "$(cat $ROOT/demo-run/heavydb.pid)"; echo "GUARD ended HeavyDB at $m MiB in: $(cat "$L/phase")" >> "$L/guard"; exit
  fi; done ) & watch=$!
run() { phase "$1"; shift; "$@" > "$L/$(cat "$L/phase")" 2>&1 || { bad=1; echo "failed: $(cat "$L/phase")"; }; }
run sqlcheck "$P" test_sqlcheck.py
run turns "$P" test_turns.py
run login "$P" check_login.py
page=""
if ! ss -ltnH "sport = :8770" | grep -q .; then
  phase page
  "$D" "$(dirname "$A")/demo/server.py" $ROOT/data/scene_rgb.npy "$(ls -d $ROOT/data/scenes/*.SAFE)" > "$L/page" 2>&1 & page=$!
  for i in $(seq 60); do ss -ltnH "sport = :8770" | grep -q . && break; kill -0 $page 2>/dev/null || break; sleep 0.5; done
fi
run tools "$P" check_agent.py
run slow "$P" check_agent.py slow                         # alone first, then together with everything else
[ -f "$L/guard" ] || run overlap "$P" check_overlap.py
[ -n "$page" ] && { kill -TERM $page; wait $page 2>/dev/null; }
[ -f "$L/guard" ] || run distances "$D" check_distances.py
kill $watch 2>/dev/null
for f in sqlcheck turns login page tools slow overlap distances; do [ -s "$L/$f" ] && { echo "== $f"; grep -v "^Tool '" "$L/$f" | cut -c1-260; }; done
[ -f "$L/guard" ] && { cat "$L/guard"; bad=1; }
echo "most GPU memory in use by all programs, MiB:" $(awk '{if($2>m[$1])m[$1]=$2} END{for(k in m)print k, m[k]";"}' "$L/gpu")
rm -rf "$L"; [ $bad = 0 ] && echo "ALL PASSED" || echo "SOMETHING FAILED"; exit $bad
