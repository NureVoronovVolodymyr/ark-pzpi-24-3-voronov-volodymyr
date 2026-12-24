#!/bin/sh
set -eu

if [ "$#" -gt 0 ]; then
    exec "$@"
fi

SERVER_URL="${IOT_SERVER_URL:-http://api:8000}"

/app/drift_bench_iot --ble "SET server_url=${SERVER_URL}"
exec /app/drift_bench_iot --demo-run
