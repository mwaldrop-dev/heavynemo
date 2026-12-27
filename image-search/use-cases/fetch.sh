#!/bin/bash
# Download the public land use outlines (39 MB). Source and licence: SOURCES.md
# The demo does not use bridges/ and overture/infrastructure.parquet; fetch_bridges.py and "fetch_overture.py infrastructure" got them.
cd "$(dirname "$0")"; mkdir -p overture
/opt/geonemo-search/venv/bin/python -I fetch_overture.py land_use overture
