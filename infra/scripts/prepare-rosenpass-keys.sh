#!/usr/bin/env bash
set -euo pipefail
if [[ "$(id -u)" -ne 0 ]]; then echo "Run as root." >&2; exit 1; fi
command -v rosenpass >/dev/null || { echo "Install a verified Rosenpass package first." >&2; exit 1; }
mountpoint -q /run || { echo "/run must be mounted." >&2; exit 1; }
findmnt -no FSTYPE /run | grep -Eq 'tmpfs|ramfs' || { echo "/run is not memory-backed." >&2; exit 1; }

install -d -m 0700 /run/nvpn/rosenpass
umask 077
rosenpass gen-keys \
  --secret-key /run/nvpn/rosenpass/local.secret \
  --public-key /run/nvpn/rosenpass/local.public

chmod 0600 /run/nvpn/rosenpass/local.secret
chmod 0644 /run/nvpn/rosenpass/local.public
echo "Created ephemeral Rosenpass identity. Transfer ONLY local.public out-of-band."
echo "On reboot this identity is lost and peers must exchange fresh public keys."
