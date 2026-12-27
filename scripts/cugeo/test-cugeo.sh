#!/bin/bash
# Run cuGeo's own Python API test suite on the GPU, the way its run_all_suites.sh sets it up.
#   test-cugeo.sh build   make the test environment (/opt/cugeo/test-venv) and the command-line tool the tests call
#   test-cugeo.sh run     run the suite, one process per test class, 3 at a time; logs in /opt/cugeo/build/logs/api
set -euo pipefail
. /opt/cugeo/env.sh
export UV_PROJECT_ENVIRONMENT=/opt/cugeo/test-venv UV_PYTHON=$CUGEO_PREFIX/env/bin/python
export CUGEO_PYLIBCUDF_NATIVE_ENV=$CUGEO_PREFIX/env CUGEO_PYLIBCUDF_BUILD_ROOT=/opt/cugeo/pylibcudf-build
L=$CUGEO_PREFIX/logs T=/opt/cugeo/cargo-target-cli
cd $CUGEO
case ${1:?build or run} in
build)
  export CMAKE_BUILD_PARALLEL_LEVEL=6 MAX_JOBS=6 CUGEO_RUNNER_JOB_CPUS=6
  CARGO_BUILD_JOBS=6 cargo build --release --locked -p cugeo-geometry-execution --features cudf-request,postgis \
    --bin cugeo-geometry-query --target-dir $T > $L/cli-build.log 2>&1 & c=$!
  CARGO_BUILD_JOBS=4 uv sync --locked --group test > $L/test-env.log 2>&1 || { tail -20 $L/test-env.log; exit 1; }
  wait $c || { tail -20 $L/cli-build.log; exit 1; }
  ls -la $T/release/cugeo-geometry-query
  ;;
run)
  export CUGEO_RUN_GPU_TESTS=1 CUGEO_GEOMETRY_QUERY=$T/release/cugeo-geometry-query
  py=/opt/cugeo/test-venv/bin/python
  $py - > $L/api-classes.txt <<'PY'
import inspect, unittest
import tests.test_cugeo as m
load = unittest.defaultTestLoader
c = [(load.loadTestsFromTestCase(v).countTestCases(), n) for n, v in vars(m).items()
     if inspect.isclass(v) and issubclass(v, unittest.TestCase) and v.__module__ == m.__name__]
print(*("tests.test_cugeo." + n for k, n in sorted(c, reverse=True) if k), sep="\n")
PY
  rm -rf $L/api; mkdir $L/api
  # One process per class: many classes in one process aborted once with "incompatible pinned-host process envelope".
  export L py
  xargs -P 3 -I{} bash -c 'timeout 540 $py -m unittest {} > $L/api/{}.log 2>&1; echo "$? {}" >> $L/api/exits' < $L/api-classes.txt
  echo "classes: $(wc -l < $L/api/exits); with a nonzero exit:"; grep -v '^0 ' $L/api/exits || true
  echo "tests run: $(sed -n 's/^Ran \([0-9]*\) test.*/\1/p' $L/api/*.log | paste -sd+ | bc)"
  grep -hE '^(ERROR|FAIL):' $L/api/*.log | cut -c1-170 || true
  ;;
esac
