#!/bin/bash
# Install cuGeo's Python package (SQL interface, GeoPandas export) and the HeavyDB client into /opt/cugeo/venv.
# Run as root in Ubuntu-24.04. HeavyDB's client code is generated from the running build's own heavy.thrift.
set -euo pipefail
. /opt/cugeo/env.sh
export UV_PROJECT_ENVIRONMENT=/opt/cugeo/venv CARGO_BUILD_JOBS=${JOBS:-4} CARGO_TARGET_DIR=/opt/cugeo/cargo-target
# The Rust build calls cmake; use the one in cuGeo's own build environment (made by build-cugeo.sh's first step).
ln -sf $CUGEO_PREFIX/env/bin/cmake /opt/cugeo/tools/bin/cmake
# Use the build environment's Python: Ubuntu's own loads an older OpenSSL, and then cuGeo's library can fail to load.
cd $CUGEO
uv sync --locked --no-default-groups --extra geopandas --python $CUGEO_PREFIX/env/bin/python
uv pip install --python /opt/cugeo/venv/bin/python thrift==0.22.0 numpy
/opt/cugeo/venv/bin/python -c 'import pyarrow, shapely, thrift, numpy; print("pyarrow", pyarrow.__version__, "shapely", shapely.__version__, "GEOS", shapely.geos_version_string)'
