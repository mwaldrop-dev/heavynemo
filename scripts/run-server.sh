#!/bin/bash
# Run HeavyDB with default settings in the foreground. Run as root in WSL; Ctrl+C stops the server.
# It must stay attached to a terminal: WSL shuts Ubuntu down, and the server with it, when nothing is attached.
B=/opt/heavydb-build
export PATH=/usr/local/cuda/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
source /usr/local/mapd-deps/mapd-deps.sh
cd $B/build || exit 1
[ -d $B/data/catalogs ] || { mkdir -p $B/data; ./bin/initheavy --data $B/data || exit 1; }
echo "HeavyDB on localhost:6274 (SQL client) and localhost:6278 (HTTP). Ctrl+C to stop."
exec ./bin/heavydb --data $B/data --port 6274 --http-port 6278 --calcite-port 6279 "$@"
