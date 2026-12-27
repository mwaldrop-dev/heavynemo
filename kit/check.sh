#!/bin/bash
# Are the answers right on this machine? Compares ids, shapes and pairs for 100,000 buildings with GEOS, then repeats the clip.
# check.sh images   does the same for the image search page: its steps, the land use questions, "How it works" and the speed test
source "$(dirname "$0")/env.sh"
[ "$1" != images ] || exec "$KIT/image-demo.sh" check
"$KIT/server.sh" start && exec "$PY" "$LAB/pr1115/check_scale.py" "${1:-100000}" "${2:-20}"
