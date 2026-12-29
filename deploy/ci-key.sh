#!/bin/bash
# sshd supplies the offered key and TCP endpoints, never the client command.
set -euo pipefail
[[ $1 == ssh-ed25519 && $2 =~ ^[a-zA-Z0-9+/=]+$ ]]
# OpenSSH on this Ubuntu host reports the local endpoint first.
read -r dest dport src port <<< "$3"
if [[ $dport != 22 ]]; then
    read -r src port dest dport <<< "$3"
fi
[[ $dest == 100.91.67.70 && $dport == 22 && $src == 100.* ]]
/usr/bin/tailscale whois --json "$src" |
    /usr/bin/jq -e '(.Node.Tags // []) | index("tag:wqu-ci") != null' >/dev/null
printf 'restrict %s %s\n' "$1" "$2"
