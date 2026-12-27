#!/bin/bash
# Start a HeavyDB test server (new data directory) and check SQL and geo queries on the GPU. Run as root in WSL.
# CPU fallback is turned off, so a query that cannot run on the GPU fails instead of quietly using the CPU.
B=/opt/heavydb-build; D=$B/data; L=$B/logs; PORT=6274
export PATH=/usr/local/cuda/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
source /usr/local/mapd-deps/mapd-deps.sh
cd $B/build || exit 1

if ! systemctl is-active -q heavydb-test; then
  [ -d $D/catalogs ] || { mkdir -p $D; ./bin/initheavy --data $D || exit 1; }
  systemd-run --unit=heavydb-test --collect --working-directory=$B/build \
    -E PATH="$PATH" -E LD_LIBRARY_PATH="$LD_LIBRARY_PATH" -E JAVA_HOME="$JAVA_HOME" \
    -p StandardOutput=append:$L/server.log -p StandardError=append:$L/server.log \
    ./bin/heavydb --data $D --port $PORT --http-port 6278 --calcite-port 6279 \
    --allow-cpu-retry=false --allow-query-step-cpu-retry=false --enable-debug-timer=true
fi
# HyperInteractive is HeavyDB's published default password for a new local database.
SQL() { ./bin/heavysql -p HyperInteractive -u admin --port $PORT -q -t heavyai 2>&1; }
for i in $(seq 60); do echo 'select 1;' | SQL | grep -qE '^1$' && break; sleep 1; done
echo "server ready after ${i}s"
SERVERLOG=$(ls -t $D/log/heavydb.INFO $D/log/*INFO* 2>/dev/null | head -1)
echo "--- GPU lines from $SERVERLOG"; grep -iE 'gpu|cuda|device' "$SERVERLOG" | head -15

echo "--- load"
SQL <<'EOF'
\cpu
DROP TABLE IF EXISTS t_small;
DROP TABLE IF EXISTS pts;
DROP TABLE IF EXISTS zones;
CREATE TABLE t_small (id INT, name TEXT ENCODING DICT(32), val DOUBLE);
INSERT INTO t_small VALUES (1,'a',1.5),(2,'b',2.5),(3,'a',3.5),(4,'b',4.5),(5,'c',10.0);
CREATE TABLE pts (id INT, pt GEOMETRY(POINT,4326), val DOUBLE);
INSERT INTO pts SELECT i, ST_SetSRID(ST_Point(CAST(MOD(i,1000) AS DOUBLE)/100, CAST(i/1000 AS DOUBLE)/100),4326), CAST(MOD(i,7) AS DOUBLE) FROM (SELECT CAST(generate_series AS INT) AS i FROM TABLE(generate_series(0,999999)));
CREATE TABLE zones (name TEXT ENCODING DICT(32), poly GEOMETRY(POLYGON,4326));
INSERT INTO zones VALUES ('sq2x2','POLYGON((2.005 2.005,4.005 2.005,4.005 4.005,2.005 4.005,2.005 2.005))');
INSERT INTO zones VALUES ('sq1x1','POLYGON((7.005 7.005,8.005 7.005,8.005 8.005,7.005 8.005,7.005 7.005))');
EOF

Q1="SELECT name, COUNT(*), SUM(val) FROM t_small GROUP BY name ORDER BY name;"
Q2="SELECT z.name, COUNT(*) FROM pts p, zones z WHERE ST_Contains(z.poly, p.pt) GROUP BY z.name ORDER BY z.name;"
Q3="SELECT COUNT(*) FROM pts WHERE ST_Distance(pt, ST_GeomFromText('POINT(5 5)',4326)) < 1.0;"
for mode in gpu cpu; do
  echo "--- results in $mode mode (expect a 2 5 / b 2 7 / c 1 10; sq1x1 10000, sq2x2 40000; distance 31397 to 31417)"
  printf '\\%s\n\\timing\n%s\n%s\n%s\n' $mode "$Q1" "$Q2" "$Q3" | SQL
done
echo "--- plan device"
for q in "$Q1" "$Q2" "$Q3"; do printf '\\gpu\nEXPLAIN %s\n' "$q" | SQL | grep -m1 -E 'IR for the (GPU|CPU)'; done
echo "--- GPU memory held by the server"
printf '\\gpu\n%s\n\\memory_summary\n' "$Q2" | SQL
/usr/lib/wsl/lib/nvidia-smi --query-gpu=memory.used,utilization.gpu --format=csv
echo "--- device lines logged"; grep -oE 'launchGpuCode[^,]*|ExecutorDeviceType::[A-Z]+|Launching query step on (GPU|CPU)' "$SERVERLOG" | sort | uniq -c | head
echo "--- listening"; ss -ltnp | grep -E '627[489]'; wslinfo --networking-mode
