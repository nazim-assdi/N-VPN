#!/usr/bin/env bash
set -Eeuo pipefail
umask 077

exec >>/var/log/nvpn-bootstrap.log 2>&1
echo "N-VPN gateway bootstrap started"

if [[ "$(id -u)" -ne 0 ]]; then
  echo "Bootstrap must run as root" >&2
  exit 1
fi

export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y wireguard-tools nftables unbound unbound-host curl jq ca-certificates

WAN_IF="$(ip -4 route show default | awk 'NR == 1 { for (i=1; i<=NF; i++) if ($i == "dev") { print $(i+1); exit } }')"
if [[ -z "$WAN_IF" || ! "$WAN_IF" =~ ^[a-zA-Z0-9_.-]{1,15}$ ]]; then
  echo "Could not determine a valid public WAN interface" >&2
  exit 2
fi

install -d -o root -g root -m 0700 /etc/nvpn /etc/wireguard /var/lib/nvpn

cat >/etc/sysctl.d/90-nvpn-gateway.conf <<EOF
net.ipv4.ip_forward=1
net.ipv6.conf.all.forwarding=1
net.ipv6.conf.default.forwarding=1
net.ipv6.conf.${WAN_IF}.accept_ra=2
net.ipv4.conf.all.rp_filter=0
net.ipv4.conf.default.rp_filter=0
EOF
sysctl --system >/dev/null

# This N-VPN profile is dual-stack. Do not publish the gateway unless its
# provider IPv6 route and outbound IPv6 are actually working.
for attempt in $(seq 1 12); do
  if ip -6 route show default | grep -q '^default' && curl -6fsS --max-time 8 https://api64.ipify.org >/dev/null; then
    break
  fi
  if [[ "$attempt" -eq 12 ]]; then
    echo "Provider IPv6 default route or IPv6 egress is unavailable; refusing to mark this gateway ready" >&2
    exit 3
  fi
  sleep 5
done

PUBLIC_IPV4="$(curl -4fsS --max-time 12 https://api.ipify.org)"
PUBLIC_IPV6="$(curl -6fsS --max-time 12 https://api64.ipify.org)"
if [[ ! "$PUBLIC_IPV4" =~ ^([0-9]{1,3}\.){3}[0-9]{1,3}$ ]]; then
  echo "Could not determine the public IPv4 endpoint" >&2
  exit 4
fi
if ! ip -6 addr show dev "$WAN_IF" scope global | grep -q 'inet6 '; then
  echo "WAN interface has no global IPv6 address" >&2
  exit 5
fi

if [[ ! -s /etc/wireguard/wg-client.conf ]]; then
  SERVER_PRIVATE_KEY="$(wg genkey)"
  SERVER_PUBLIC_KEY="$(printf '%s' "$SERVER_PRIVATE_KEY" | wg pubkey)"
  cat >/etc/wireguard/wg-client.conf <<EOF
[Interface]
Address = 10.64.0.1/16, fd64:64::1/64
ListenPort = 51820
PrivateKey = $SERVER_PRIVATE_KEY
EOF
  chmod 0600 /etc/wireguard/wg-client.conf
  unset SERVER_PRIVATE_KEY
fi

# The nftables tables are private to N-VPN. Do not flush other firewall managers.
cat >/etc/nvpn/nvpn.nft <<EOF
table inet nvpn {
  chain input {
    type filter hook input priority -10; policy accept;
    # The only service exposed to enrolled VPN clients on the gateway itself is private DNS.
    iifname "wg-client" ip daddr 10.64.0.1 udp dport 53 counter accept
    iifname "wg-client" ip daddr 10.64.0.1 tcp dport 53 counter accept
    iifname "wg-client" counter drop
  }
  chain forward {
    type filter hook forward priority -10; policy accept;
    # VPN clients may initiate internet-bound traffic only through the public uplink.
    iifname "wg-client" oifname "$WAN_IF" ip saddr 10.64.0.0/16 counter accept
    iifname "wg-client" oifname "$WAN_IF" ip6 saddr fd64:64::/64 counter accept
    # Return traffic must be part of an established/related client connection.
    iifname "$WAN_IF" oifname "wg-client" ip daddr 10.64.0.0/16 ct state established,related counter accept
    iifname "$WAN_IF" oifname "wg-client" ip6 daddr fd64:64::/64 ct state established,related counter accept
    iifname "$WAN_IF" oifname "wg-client" ip daddr 10.64.0.0/16 counter drop
    iifname "$WAN_IF" oifname "wg-client" ip6 daddr fd64:64::/64 counter drop
    # No client-forwarded packet may escape through an unexpected interface.
    iifname "wg-client" counter drop
  }
}
table ip nvpn_nat {
  chain postrouting {
    type nat hook postrouting priority srcnat; policy accept;
    ip saddr 10.64.0.0/16 oifname "$WAN_IF" masquerade
  }
}
table ip6 nvpn_nat6 {
  chain postrouting {
    type nat hook postrouting priority srcnat; policy accept;
    ip6 saddr fd64:64::/64 oifname "$WAN_IF" masquerade
  }
}
EOF

cat >/usr/local/sbin/nvpn-apply-firewall <<'EOF'
#!/usr/bin/env bash
set -euo pipefail
nft delete table inet nvpn 2>/dev/null || true
nft delete table ip nvpn_nat 2>/dev/null || true
nft delete table ip6 nvpn_nat6 2>/dev/null || true
nft -f /etc/nvpn/nvpn.nft
EOF
chmod 0750 /usr/local/sbin/nvpn-apply-firewall

cat >/etc/systemd/system/nvpn-firewall.service <<'EOF'
[Unit]
Description=N-VPN gateway forwarding firewall
DefaultDependencies=yes
After=local-fs.target
Before=wg-quick@wg-client.service

[Service]
Type=oneshot
RemainAfterExit=yes
ExecStart=/usr/local/sbin/nvpn-apply-firewall

[Install]
WantedBy=multi-user.target
EOF

mkdir -p /etc/systemd/system/wg-quick@wg-client.service.d
cat >/etc/systemd/system/wg-quick@wg-client.service.d/10-nvpn-firewall.conf <<'EOF'
[Unit]
Requires=nvpn-firewall.service
After=nvpn-firewall.service network-online.target
Wants=network-online.target
EOF

cat >/etc/unbound/unbound.conf.d/nvpn.conf <<'EOF'
server:
  interface: 10.64.0.1
  port: 53
  do-ip4: yes
  do-ip6: no
  access-control: 10.64.0.0/16 allow
  access-control: 0.0.0.0/0 refuse
  hide-identity: yes
  hide-version: yes
  qname-minimisation: yes
  harden-dnssec-stripped: yes
  use-syslog: no
  verbosity: 0
EOF

cat >/etc/nvpn/location.env <<EOF
LOCATION_ID='@@LOCATION_ID@@'
CITY='@@CITY@@'
COUNTRY='@@COUNTRY@@'
COUNTRY_CODE='@@COUNTRY_CODE@@'
PROVIDER='Hetzner Cloud'
PUBLIC_IPV4='$PUBLIC_IPV4'
PUBLIC_IPV6='$PUBLIC_IPV6'
WAN_INTERFACE='$WAN_IF'
EOF
chmod 0644 /etc/nvpn/location.env

systemctl daemon-reload
systemctl enable --now nvpn-firewall.service
systemctl enable --now wg-quick@wg-client.service
# Unbound binds to the tunnel address, so start it only after WireGuard assigns that address.
systemctl enable --now unbound.service

wg show wg-client >/dev/null
nft list table inet nvpn >/dev/null
systemctl is-active --quiet unbound.service
systemctl is-active --quiet wg-quick@wg-client.service

cat >/var/lib/nvpn/bootstrap.ready <<EOF
provider=Hetzner Cloud
location=@@LOCATION_ID@@
endpoint=$PUBLIC_IPV4:51820
ipv6_egress=$PUBLIC_IPV6
EOF
chmod 0600 /var/lib/nvpn/bootstrap.ready
echo "N-VPN gateway bootstrap completed for @@CITY@@, @@COUNTRY@@ at $PUBLIC_IPV4:51820"
