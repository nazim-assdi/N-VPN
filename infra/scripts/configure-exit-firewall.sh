#!/usr/bin/env bash
set -euo pipefail

EXIT_IF="${NVPN_EXIT_IF:-wg-exit}"
WAN_IF="${NVPN_WAN_IF:?Set NVPN_WAN_IF to the real public/WAN interface}"
for value in "$EXIT_IF" "$WAN_IF"; do
  [[ "$value" =~ ^[a-zA-Z0-9_.-]{1,15}$ ]] || { echo "Invalid interface name" >&2; exit 2; }
done
ip link show "$EXIT_IF" >/dev/null
ip link show "$WAN_IF" >/dev/null

install -d -m 0755 /etc/sysctl.d
cat >/etc/sysctl.d/90-nvpn-forwarding.conf <<'EOF'
net.ipv4.ip_forward=1
net.ipv4.conf.all.rp_filter=0
net.ipv4.conf.default.rp_filter=0
EOF
sysctl --system >/dev/null

nft list table inet nvpn_exit_forward >/dev/null 2>&1 && nft delete table inet nvpn_exit_forward || true
nft list table ip nvpn_exit_nat >/dev/null 2>&1 && nft delete table ip nvpn_exit_nat || true
nft -f - <<EOF
table inet nvpn_exit_forward {
  chain forward {
    type filter hook forward priority -10; policy accept;
    iifname "$EXIT_IF" oifname "$WAN_IF" ip saddr 10.64.0.0/16 counter accept
    iifname "$WAN_IF" oifname "$EXIT_IF" ct state established,related counter accept
    iifname "$EXIT_IF" counter drop
  }
}
table ip nvpn_exit_nat {
  chain postrouting {
    type nat hook postrouting priority srcnat; policy accept;
    ip saddr 10.64.0.0/16 oifname "$WAN_IF" masquerade
  }
}
EOF
echo "Exit forwarding/NAT is restricted to client subnet 10.64.0.0/16."
