#!/usr/bin/env bash
set -Eeuo pipefail
umask 077

if [[ "$(id -u)" -ne 0 ]]; then
  echo "Run this installer as root: sudo ./install-private-server.sh" >&2
  exit 1
fi

ROOT="$(cd -- "$(dirname -- "\${BASH_SOURCE[0]}")" && pwd)"
BOX_BIN="\${ROOT}/nvpn-box"
MANAGER_BIN="\${ROOT}/nvpn-server-manager"
UNIT_DIR="/etc/systemd/system"

for file in "$BOX_BIN" "$MANAGER_BIN"; do
  if [[ ! -s "$file" ]]; then
    echo "Required N-VPN server binary is missing: $file" >&2
    echo "Download the nvpn-private-server-linux artifact from N-VPN GitHub Actions." >&2
    exit 2
  fi
done

if [[ "$(uname -s)" != "Linux" ]] || ! command -v systemctl >/dev/null 2>&1; then
  echo "N-VPN private server currently requires a systemd Linux host." >&2
  exit 3
fi

install -o root -g root -m 0755 "$BOX_BIN" /usr/local/bin/nvpn-box
install -o root -g root -m 0755 "$MANAGER_BIN" /usr/local/bin/nvpn-server-manager
install -d -o root -g root -m 0700 /etc/nvpn-box /var/lib/nvpn-server
install -o root -g root -m 0644 "$ROOT/nvpn-box.service" "$UNIT_DIR/nvpn-box.service"
install -o root -g root -m 0644 "$ROOT/nvpn-server-manager.service" "$UNIT_DIR/nvpn-server-manager.service"

if [[ ! -e /dev/net/tun ]]; then
  echo "The host has no /dev/net/tun. Enable TUN support in the VPS provider first." >&2
  exit 4
fi

systemctl daemon-reload
systemctl enable nvpn-box.service nvpn-server-manager.service
# First startup auto-creates server config, starts nvpn-box, and prints an
# admin token plus nvpn:// invite into the system journal.
systemctl restart nvpn-server-manager.service

for attempt in $(seq 1 30); do
  if systemctl is-active --quiet nvpn-server-manager.service; then
    break
  fi
  sleep 2
done

if ! systemctl is-active --quiet nvpn-server-manager.service; then
  echo "N-VPN private server manager did not start; inspect its journal privately." >&2
  echo "  sudo journalctl -u nvpn-server-manager.service -n 100 --no-pager" >&2
  exit 5
fi

echo "N-VPN private server manager is active."
echo "Check services: sudo systemctl status nvpn-server-manager nvpn-box"
echo "The manager prints a one-time admin token and nvpn:// invite to its journal."
echo "Treat journal output as secret; do not paste tokens or invite URLs into public issues."
echo "Required provider firewall ports: TCP 80, TCP 443, and TCP/UDP 51820."
