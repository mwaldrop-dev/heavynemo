#!/bin/bash
# Check cuGeo and the bridge, then run the small-scale comparison. Run as root in Ubuntu-24.04 with HeavyDB running.
# Nothing else heavy should be using the machine, or the times are not comparable.
set -euo pipefail
. /opt/cugeo/env.sh
cd "$(dirname "$0")"
py=/opt/cugeo/venv/bin/python
timeout 2 bash -c '</dev/tcp/localhost/6274' || { echo "HeavyDB is not running on localhost:6274. Start it with run-all.sh."; exit 1; }
$py check_cugeo.py
$py check_bridge.py 10000
$py scale.py 10000 100000
