#!/usr/bin/env bash
set -euo pipefail

CLIENT_IF="${NVPN_CLIENT_IF:-wg-client}"
EXIT_IF="${NVPN_EXIT_IF:-wg-exit}"
for value in "$CLIENT_IF" "$EXIT_IF"; do
  [[ "$value" =~ ^[a-zA-Z0-9_.-]{1,15}$ ]] || { echo "Invalid interface name" >&2; exit 2; }
done
ip link show "$CLIENT_IF" >/dev/null
ip link show "$EXIT_IF" >/dev/null

if ip rule show | grep -Eq '^100:'; then
  echo "Policy priority 100 is already in use; inspect ip rule before proceeding." >&2
  exit 3
fi
if ip route show table 100 | grep -q .; then
  echo "Routing table 100 is not empty; inspect it before proceeding." >&2
  exit 3
fi

install -d -m 0755 /etc/sysctl.d
cat >/etc/sysctl.d/90-nvpn-forwarding.conf <<'EOF'
net.ipv4.ip_forward=1
net.ipv4.conf.all.rp_filter=0
net.ipv4.conf.default.rp_filter=0
EOF
sysctl --system >/dev/null

ip route replace default dev "$EXIT_IF" table 100
ip rule add priority 100 from 10.64.0.0/16 table 100

# Own only the N-VPN table; never flush the host's global firewall.
nft list table inet nvpn_entry >/dev/null 2>&1 && nft delete table inet nvpn_entry || true
nft -f - <<EOF
table inet nvpn_entry {
  chain forward {
    type filter hook forward priority -10; policy accept;
    iifname "$CLIENT_IF" oifname "$EXIT_IF" ip saddr 10.64.0.0/16 counter accept
    iifname "$EXIT_IF" oifname "$CLIENT_IF" ip daddr 10.64.0.0/16 ct state established,related counter accept
    iifname "$CLIENT_IF" counter drop
  }
}
EOF
echo "Entry forwarding is restricted to $EXIT_IF. Confirm route and firewall from console."
