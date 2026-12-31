#!/bin/sh
# A real Home Assistant with invented devices, among them all of Willow House, on this computer only, to try the connection. It needs Podman (or: ENGINE=docker).
#   tools/try/home-assistant.sh        starts it, prints the address and writes the key to the file you name in KEY_FILE
#   tools/try/home-assistant.sh stop   removes it
set -eu; E="${ENGINE:-podman}"; N=our-home-try; P="${HA_PORT:-47881}"; I="ghcr.io/home-assistant/home-assistant:${HA_VERSION:-2026.12.4}"; cd "$(dirname "$0")"
$E rm -f -t 2 $N >/dev/null 2>&1 || true; [ "${1:-}" = stop ] && exit 0
: "${KEY_FILE:?Set KEY_FILE to a file outside this folder}"
$E create --name $N -p "127.0.0.1:$P:8123" "$I" >/dev/null; T=$(mktemp -d); mkdir "$T/custom_components"; cp -r willow "$T/custom_components/"; mkdir "$T/custom_components/willow/pictures"; for q in front-dusk terrace-night pool-evening living-room; do cp ../../docs/pictures/$q.webp "$T/custom_components/willow/pictures/"; done; python3 devices.py > "$T/custom_components/willow/devices.json"; $E cp configuration.yaml $N:/config/configuration.yaml; $E cp "$T/custom_components" $N:/config/; rm -r "$T"; $E start $N >/dev/null
i=0; until $E exec $N curl -sf http://127.0.0.1:8123/api/onboarding >/dev/null 2>&1; do i=$((i+1)); [ $i -lt 120 ] || { echo "It did not start"; exit 1; }; sleep 1; done
$E exec -d $N sh -c 'while :; do ffmpeg -loglevel error -re -loop 1 -framerate 15 -i /config/custom_components/willow/pictures/pool-evening.webp -vf "scale=1280:720,drawbox=x=mod(t*120\\,1280):y=20:w=60:h=60:color=white:t=fill,format=yuv420p" -c:v libx264 -preset veryfast -tune zerolatency -g 30 -f mpegts -listen 1 http://127.0.0.1:8555/live.ts; sleep 1; done'  # a camera with real video
umask 077; $E exec -i $N python3 - < begin.py > "$KEY_FILE"; [ -s "$KEY_FILE" ]; echo "Home Assistant: http://127.0.0.1:$P (user try, password try-only-here)"
