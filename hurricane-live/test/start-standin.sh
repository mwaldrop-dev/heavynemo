#!/bin/bash
# TEST ONLY: the demo with standin.py in place of Claude, with its own data folder /opt/hurricane-live-test. Stop: HL_DATA=/opt/hurricane-live-test bash stop-live.sh
H="$(cd "$(dirname "$0")" && pwd)"; export HL_DATA=/opt/hurricane-live-test HL_STANDIN=1
mkdir -p $HL_DATA; [ -e $HL_DATA/towns ] || ln -s /opt/hurricane-live/towns $HL_DATA/towns
exec bash "$H/../live.sh" "$H/standin.py"
