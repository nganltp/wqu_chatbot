#!/bin/bash
# Linux integration test: real atomic directory exchange, simulated Docker failure.
set -euo pipefail
cd "$(dirname "$0")"
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
sed -e "s|^cd /home/ubuntu/wqu-chatbot$|cd $tmp|" -e '/^chown /d' refresh.sh > "$tmp/run.sh"
cd "$tmp"
mkdir -p data/qdrant
echo original > data/qdrant/id
cat > docker <<'MOCK'
#!/bin/bash
set -eu
case "$4" in
  run) echo next >data/qdrant_staging/id; touch data/qdrant_staging/.changed ;;
  stop) touch stopped ;;
  up) if test -e fail; then mv fail failed; exit 1; fi; unlink stopped ;;
  *) exit 99 ;;
esac
MOCK
cat > curl <<'MOCK'
#!/bin/bash
echo '{"status":"ok"}'
MOCK
chmod +x docker curl
export PATH="$tmp:$PATH"
bash run.sh rag-check
test ! -e stopped && test ! -e data/qdrant_staging
touch fail
if bash run.sh rag-refresh; then exit 1; fi
test -e failed
test ! -e stopped
test "$(cat data/qdrant/id)" = original
bash run.sh rag-refresh
test "$(cat data/qdrant/id)" = next
test "$(cat data/qdrant_backup/id)" = original
test ! -e stopped
