#!/bin/bash
# Run once as root on the WQU host, after reviewing the local deployment scripts.
set -euo pipefail
cd "$(dirname "$0")"
if ! id wqu-deploy >/dev/null 2>&1; then
    useradd --system --no-create-home --home-dir /var/empty --shell /bin/sh wqu-deploy
fi
install -d -m 755 /var/empty
install -m 755 -o root -g root ci-key.sh /usr/local/sbin/wqu-ci-key
install -m 755 -o root -g root release.sh /usr/local/sbin/wqu-release
echo 'wqu-deploy ALL=(root) NOPASSWD: /usr/local/sbin/wqu-release ""' > wqu-ci.sudoers.tmp
visudo -cf wqu-ci.sudoers.tmp
install -m 440 -o root -g root wqu-ci.sudoers.tmp /etc/sudoers.d/wqu-ci
unlink wqu-ci.sudoers.tmp
install -m 644 -o root -g root ssh-wqu.conf /etc/ssh/sshd_config.d/99-wqu-deploy.conf
if ! /usr/sbin/sshd -t; then
    unlink /etc/ssh/sshd_config.d/99-wqu-deploy.conf
    exit 1
fi
systemctl reload ssh
