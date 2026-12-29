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

# %C order differs across OpenSSH builds. Reject non-CI nodes in both orders.
sed 's|/usr/bin/tailscale|tailscale|;s|/usr/bin/jq|jq|' "$OLDPWD/ci-key.sh" > ci-key.sh
cat > tailscale <<'MOCK'
#!/bin/bash
if [[ $1 == ip && $2 == -4 ]]; then echo 100.64.0.1; exit 0; fi
[[ $1 == whois && $3 == 100.64.0.2 ]] || exit 1
echo '{"Node":{"Tags":["tag:wqu-ci"]}}'
MOCK
chmod +x tailscale
bash ci-key.sh ssh-ed25519 AAAA "100.64.0.1 22 100.64.0.2 38788"
bash ci-key.sh ssh-ed25519 AAAA "100.64.0.2 38788 100.64.0.1 22"
if bash ci-key.sh ssh-ed25519 AAAA "100.64.0.1 22 100.64.0.3 12345"; then exit 1; fi
if bash ci-key.sh ssh-ed25519 AAAA "100.64.0.4 22 100.64.0.2 38788"; then exit 1; fi
