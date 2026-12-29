#!/bin/bash
# Exercise the deployed script against stub commands without touching live Docker.
set -eu
cd "$(dirname "$0")"
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
sed "s|^cd /home/ubuntu/wqu-chatbot$|cd $tmp|" release.sh > "$tmp/release.sh"
cd "$tmp"
export PATH="$tmp:$PATH" SHA=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
printf '#!/bin/bash\necho "$SHA"\n' > git
printf '#!/bin/bash\nexit 0\n' > flock
cat > docker <<'MOCK'
#!/bin/bash
echo "$*" >> commands
case "$1" in
  inspect) echo previous ;;
  compose) if [[ -f fail ]]; then mv fail failed; exit 1; fi ;;
esac
MOCK
cat > curl <<'MOCK'
#!/bin/bash
printf '{"revision":"%s","status":"ok"}' "$SHA"
MOCK
chmod +x git flock docker curl
if bash release.sh <<< 'invalid'; then exit 1; fi
if bash release.sh <<< bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb; then exit 1; fi
test ! -e commands
touch fail
if bash release.sh <<< "$SHA"; then exit 1; fi
grep -q 'tag previous wqu-chatbot-api:latest' commands
test "$(grep -c '^compose ' commands)" = 2
test ! -e .deployed-revision
bash release.sh <<< "$SHA"
test "$(cat .deployed-revision)" = "$SHA"
