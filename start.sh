#!/bin/sh
# Starts the demo on this computer only. "./start.sh my/home.json" shows your own drawing with made-up readings.
cd "$(dirname "$0")" || exit 1
mkdir -p data
if [ -f data/demo.pid ] && kill -0 "$(cat data/demo.pid)" 2>/dev/null; then echo "It is running already. Open http://127.0.0.1:${PORT:-47870}"; exit 0; fi
python3 -m ourhome check "${1:-home.json}" || exit 1
nohup python3 -m ourhome demo "${1:-home.json}" "${PORT:-47870}" > data/demo.log 2>&1 &
echo $! > data/demo.pid
sleep 1
if kill -0 "$(cat data/demo.pid)" 2>/dev/null; then echo "Open http://127.0.0.1:${PORT:-47870}"; else cat data/demo.log; rm -f data/demo.pid; exit 1; fi
