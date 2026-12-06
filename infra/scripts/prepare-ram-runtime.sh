#!/usr/bin/env bash
set -euo pipefail
if [[ "$(id -u)" -ne 0 ]]; then echo "Run as root." >&2; exit 1; fi

# /run is normally tmpfs on systemd Linux. Keep ephemeral peer PSKs and state there.
mountpoint -q /run || { echo "/run is not a mountpoint; refusing RAM-only setup." >&2; exit 2; }
findmnt -no FSTYPE /run | grep -Eq 'tmpfs|ramfs' || { echo "/run is not memory-backed; refusing." >&2; exit 2; }

install -d -m 0700 /run/nvpn /run/nvpn/psk /run/nvpn/rosenpass
install -d -m 0755 /etc/systemd/journald.conf.d
cat >/etc/systemd/journald.conf.d/90-nvpn-volatile.conf <<'EOF'
[Journal]
Storage=volatile
RuntimeMaxUse=64M
ForwardToSyslog=no
EOF
systemctl restart systemd-journald
swapoff -a
systemctl mask systemd-coredump.socket systemd-coredump@.service >/dev/null 2>&1 || true

echo "N-VPN runtime folders are tmpfs-backed. This does not make the root filesystem diskless."
