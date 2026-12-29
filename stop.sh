#!/bin/sh
# Stops the demo that start.sh started, and nothing else.
cd "$(dirname "$0")" || exit 1
[ -f data/demo.pid ] || { echo "It is not running."; exit 0; }
pid=$(cat data/demo.pid)
if ps -p "$pid" -o args= 2>/dev/null | grep -q "ourhome demo"; then kill "$pid"; echo "Stopped."; else echo "It was not running."; fi
rm -f data/demo.pid
