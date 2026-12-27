#!/bin/bash
# Python environment for the agent tools: the MCP library version GeoNeMo uses, and GeoNeMo's own client library from
# its source folder. Separate from the demo page's environment. No GPU, no server.
set -euo pipefail
ROOT=/opt/geonemo-search
export UV_CACHE_DIR=$ROOT/cache/uv UV_PYTHON_DOWNLOADS=never PYTHONDONTWRITEBYTECODE=1
UV=/opt/cugeo/tools/bin/uv PY=$ROOT/agent-venv/bin/python
T=$($ROOT/venv/bin/python -c 'from importlib.metadata import version as v; print(v("thrift"))')
[ -d $ROOT/agent-venv ] || $UV venv -q --python /usr/bin/python3.12 $ROOT/agent-venv
# Build the client from a copy, so that nothing is written into the GeoNeMo source folder.
B=$(mktemp -d); trap 'rm -rf "$B"' EXIT
cp -r $ROOT/src/GeoNeMo/contracts/client "$B/client"
$UV pip install -q --python $PY numpy pyarrow pyproj "thrift==$T" "mcp==2.2.0" "$B/client"
$PY - <<'E'
from importlib.metadata import version as v
from thrift.protocol import fastbinary
from geonemo.client import ArtifactDraft
print("mcp", v("mcp"), "geonemo-client", v("geonemo-client"), "thrift is accelerated")
E
