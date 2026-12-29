#!/bin/bash
# Installed by the operator, never executed from the incoming checkout.
set -euo pipefail
cd /home/ubuntu/wqu-chatbot
exec 9>.release.lock
flock -n 9 || { echo "Release already running"; exit 1; }
read -r sha
case "$sha" in
    rag-refresh|rag-check) exec /usr/local/sbin/wqu-refresh "$sha" ;;
esac
[[ $sha =~ ^[0-9a-f]{40}$ ]] || exit 2
repo=https://github.com/nganltp/wqu_chatbot.git
current_main() {
    git ls-remote --exit-code "$repo" refs/heads/main | cut -f1
}
[[ $(current_main) == "$sha" ]] || { echo 'Not current main'; exit 1; }
dir=$(mktemp -d)
trap 'rm -rf -- "$dir"' EXIT
git clone --quiet --branch main --single-branch --depth=1 "$repo" "$dir"
[[ $(git -C "$dir" rev-parse HEAD) == "$sha" ]]
compose=(docker compose -f deploy/compose.yaml)
image=wqu-chatbot-api
previous=$(docker inspect --format '{{.Image}}' wqu-chatbot-api-1)
docker build --build-arg "REVISION=$sha" -f "$dir/deploy/Dockerfile" -t "$image:candidate" "$dir"
docker run --rm --network none --memory 512m --entrypoint python "$image:candidate" -c 'import wqu_chatbot.api'
[[ $(current_main) == "$sha" ]] || exit 1
docker tag "$previous" "$image:rollback"
start_api() {
    "${compose[@]}" up -d --no-build --no-deps --force-recreate --wait --wait-timeout 60 api
}
rollback() {
    trap - ERR
    echo "Restoring previous API image"
    docker tag "$previous" "$image:latest"
    start_api
    exit 1
}
docker tag "$image:candidate" "$image:latest"
start_api || rollback
curl -fsS --max-time 8 http://127.0.0.1:8000/health |
    jq -e --arg sha "$sha" '.status == "ok" and .revision == $sha' || rollback
printf '%s\n' "$sha" > .deployed-revision
echo "Deployed $sha"
