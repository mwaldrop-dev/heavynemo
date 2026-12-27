#!/bin/bash
# The test in method.md. CPU only, apart from HeavyDB being up for a moment to list the very large buildings.
set -euo pipefail
cd "$(dirname "$0")/.."
R=/opt/geonemo-search; O=$R/data/use-cases; mkdir -p $O; export PYTHONDONTWRITEBYTECODE=1
[ -f $O/big.npy ] || bash agent/with-server.sh $R/venv/bin/python use-cases/big_buildings.py $O/big.npy
time $R/venv/bin/python use-cases/test_kinds.py $R/data/variant-128-64/vectors/sentinel2 $O/big.npy use-cases/results.json
