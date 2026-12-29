#!/bin/bash
# Caller holds the same flock as code deployments. No untrusted shell arguments.
set -euo pipefail
cd /home/ubuntu/wqu-chatbot
compose=(docker compose -f deploy/compose.yaml)
stage=data/qdrant_staging
live=data/qdrant
backup=data/qdrant_backup
test -d "$live" && test ! -L "$live" || exit 1
if [[ -e $stage ]]; then echo 'Staging path occupied, inspect before retry'; exit 1; fi
mkdir -m 700 "$stage"
chown 1000:1000 "$stage"
cleanup() { rm -rf -- "$stage"; }
trap cleanup EXIT
"${compose[@]}" run --rm -T --no-deps \
    -v /usr/local/lib/wqu-rag:/pipeline:ro \
    -e QDRANT_LOCAL_PATH=/app/data/qdrant_staging api python /pipeline/rag.py build
if [[ $1 == rag-check ]]; then echo 'Dry run passed'; exit 0; fi
if [[ ! -f $stage/.changed ]]; then echo 'No changes, keeping live index'; exit 0; fi
unlink "$stage/.changed"
# Atomic directory exchange on Linux. Keep the last known good index.
exchange() {
    python3 - "$live" "$stage" <<'PY'
import ctypes, os, sys
libc=ctypes.CDLL(None,use_errno=True)
if libc.renameat2(-100,os.fsencode(sys.argv[1]),-100,os.fsencode(sys.argv[2]),2):
    raise OSError(ctypes.get_errno(),"Qdrant directory exchange failed")
PY
}
start() {
    "${compose[@]}" up -d --wait --wait-timeout 60 --no-build --no-deps api &&
        curl -fsS --max-time 8 http://127.0.0.1:8000/health | jq -e '.status=="ok"'
}
trap - EXIT
"${compose[@]}" stop -t 30 api
if ! exchange; then start; exit 1; fi
if ! start; then
    echo "Health failed, restoring previous index"
    "${compose[@]}" stop -t 30 api
    exchange
    start
    cleanup
    exit 1
fi
rm -rf -- "$backup"
mv "$stage" "$backup"
echo "Updated Qdrant and retained previous index"
