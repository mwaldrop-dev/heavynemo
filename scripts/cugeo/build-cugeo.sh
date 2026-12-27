#!/bin/bash
# Build cuGeo's native libraries with its own script, then its Python package. Run as root in Ubuntu-24.04.
# Output: /opt/cugeo/build (native) and /opt/cugeo/src/cugeo-geometry/.venv (Python).
# The largest compile processes need about 7 GB each and WSL has 47 GB, so the default is 6 jobs.
# Safe to run again: finished parts are reused.
set -euo pipefail
. /opt/cugeo/env.sh
cd $CUGEO
tools/build_native.sh --prefix $CUGEO_PREFIX --jobs ${JOBS:-6} "$@"
