#!/bin/bash
# Run a wider set of queries in GPU and CPU mode and compare the answers. Needs the server and tables
# from test-heavydb.sh. CPU fallback is off on that server, so a GPU problem shows up as an error.
cd /opt/heavydb-build/build || exit 1
source /usr/local/mapd-deps/mapd-deps.sh
SQL() { timeout 60 ./bin/heavysql -p HyperInteractive -u admin -q -t heavyai 2>&1 | grep -v '^Execution time'; }
SQL >/dev/null <<'EOF'
\cpu
DROP TABLE IF EXISTS lines;
CREATE TABLE lines (id INT, l GEOMETRY(LINESTRING,4326));
INSERT INTO lines VALUES (1,'LINESTRING(0 0,3 4,6 0)');
INSERT INTO lines VALUES (2,'LINESTRING(1 1,2 1)');
DROP TABLE IF EXISTS mp;
CREATE TABLE mp (id INT, g GEOMETRY(MULTIPOLYGON,4326));
INSERT INTO mp VALUES (1,'MULTIPOLYGON(((1.005 1.005,2.005 1.005,2.005 2.005,1.005 2.005,1.005 1.005)),((5.005 5.005,6.005 5.005,6.005 6.005,5.005 6.005,5.005 5.005)))');
EOF
i=0; bad=0
while IFS= read -r q; do
  [ -z "$q" ] && continue
  i=$((i+1)); t0=$(date +%s%N)
  g=$(printf '\\gpu\n%s\n' "$q" | SQL); ms=$(( ($(date +%s%N)-t0)/1000000 ))
  c=$(printf '\\cpu\n%s\n' "$q" | SQL)
  d=$(printf '\\gpu\nEXPLAIN %s\n' "$q" | SQL | grep -m1 -oE 'IR for the (GPU|CPU)')
  if [ "$g" = "$c" ] && ! grep -qiE 'error|exception|thrift|cannot|not supported|must' <<<"$g"; then s=SAME; else s=DIFF; bad=$((bad+1)); fi
  echo "$s ${ms}ms [$d] $q => $(tr '\n' ' ' <<<"$g" | cut -c1-160)"
  [ $s = DIFF ] && echo "     cpu => $(tr '\n' ' ' <<<"$c" | cut -c1-160)"
done <<'EOF'
SELECT COUNT(*), SUM(val), MIN(id), MAX(id) FROM pts;
SELECT CAST(val AS INT) AS k, COUNT(*) FROM pts GROUP BY k ORDER BY k;
SELECT COUNT(DISTINCT id) FROM pts;
SELECT COUNT(*) FROM (SELECT id, COUNT(*) AS n FROM pts GROUP BY id) WHERE n = 1;
SELECT COUNT(*) FROM pts WHERE ST_X(pt) > 5 AND ST_Y(pt) < 5;
SELECT COUNT(*) FROM pts p, zones z WHERE ST_Contains(z.poly, p.pt);
SELECT COUNT(*) FROM pts p, zones z WHERE ST_Intersects(z.poly, p.pt);
SELECT COUNT(*) FROM pts p, mp m WHERE ST_Contains(m.g, p.pt);
SELECT COUNT(*) FROM pts p, mp m WHERE ST_Intersects(m.g, p.pt);
SELECT COUNT(*) FROM pts WHERE ST_DWithin(pt, ST_GeomFromText('POINT(5 5)',4326), 0.995);
SELECT COUNT(*) FROM pts p, lines l WHERE l.id = 1 AND ST_Distance(p.pt, l.l) < 0.505;
SELECT COUNT(*) FROM pts p, zones z WHERE z.name = 'sq1x1' AND ST_Distance(p.pt, z.poly) < 0.5033;
SELECT COUNT(*) FROM pts WHERE ST_Distance(CAST(pt AS GEOGRAPHY), CAST(ST_GeomFromText('POINT(5 5)',4326) AS GEOGRAPHY)) < 50000;
SELECT COUNT(*) FROM pts WHERE ST_X(ST_Transform(pt, 900913)) > 500000;
SELECT z.name, ROUND(ST_Area(z.poly), 4), ROUND(ST_Perimeter(z.poly), 4) FROM zones z ORDER BY z.name;
SELECT id, ROUND(ST_Length(l), 4), ST_NPoints(l) FROM lines ORDER BY id;
SELECT COUNT(*) FROM zones a, zones b WHERE ST_Intersects(a.poly, b.poly);
SELECT a.id, b.id, ST_Intersects(a.l, b.l) FROM lines a, lines b WHERE a.id < b.id;
EOF
echo "queries: $i, mismatched or failed: $bad"
ls /opt/heavydb-build/data/log/heavydb.FATAL.* 2>/dev/null | wc -l | sed 's/$/ fatal logs in total (1 is the earlier crash)/'
