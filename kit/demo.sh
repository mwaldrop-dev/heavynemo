#!/bin/bash
# The side-by-side page, at http://localhost:8765 on this machine. Ctrl+C stops the page; HeavyDB keeps running (server.sh stop).
# From another computer:  ssh -L 8765:localhost:8765 USER@MACHINE   and open the same address there.
source "$(dirname "$0")/env.sh"
"$KIT/server.sh" start && exec "$PY" "$LAB/demo/demo.py"
