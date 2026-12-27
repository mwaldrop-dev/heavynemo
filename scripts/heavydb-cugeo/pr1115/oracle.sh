#!/bin/bash
# Run pull request 1115's own test suite against the server on port 6294. Output goes to /opt/heavydb-cugeo-pr1115/oracle.
B=/opt/heavydb-cugeo-pr1115; S=$B/heavydb/Tests/geo/cugeo_oracle; W=$B/oracle
source /usr/local/mapd-deps/mapd-deps.sh
mkdir -p $W/pairs $W/unary && cp -r $S/fixtures $W/
sed "s#/tmp/cugeo-oracle/#$W/#" $S/setup_fixtures.sql > $W/pairs/setup_fixtures.sql
sed "s#/data/heavyai/heavydb-internal-build/src/Tests/geo/cugeo_oracle/#$W/#" $S/setup_unary.sql > $W/unary/setup_fixtures.sql
cp $S/probes_all.sql $W/pairs/; cp $S/probes_unary.sql $W/unary/
for k in pairs unary; do
  p=probes_all.sql; e=answers_cugeo_expected.csv
  [ $k = unary ] && { p=probes_unary.sql; e=answers_unary_expected.csv; }
  python3 -I $S/capture_cugeo.py $W/$k/$p $W/$k/out $B/build/bin/heavysql 6294 | tail -2
  echo "== $k"; python3 -I $S/compare.py $S/$e $W/$k/out/answers_cugeo.csv > $W/$k/summary.txt; sed -n '1,8p' $W/$k/summary.txt
done
