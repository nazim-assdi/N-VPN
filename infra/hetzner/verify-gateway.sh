#!/usr/bin/env bash
set -Eeuo pipefail
umask 077

if [[ "$(id -u)" -ne 0 ]]; then
  exec sudo "$0" "$@"
fi

source /etc/nvpn/location.env
[[ -s /var/lib/nvpn/bootstrap.ready ]] || {
  echo "Bootstrap completion marker is missing." >&2
  exit 2
}

systemctl is-active --quiet nvpn-firewall.service
systemctl is-active --quiet wg-quick@wg-client.service
systemctl is-active --quiet unbound.service
wg show wg-client >/dev/null
nft list table inet nvpn | grep -q 'iifname "wg-client" ip daddr 10.64.0.1 udp dport 53'
nft list table inet nvpn | grep -q 'iifname "wg-client" ip daddr 10.64.0.1 tcp dport 53'
nft list table inet nvpn | grep -q 'iifname "wg-client" counter drop'
nft list table inet nvpn | grep -q 'ct state established,related'
nft list table inet nvpn | grep -q 'oifname "wg-client" ip daddr 10.64.0.0/16 counter drop'
nft list table inet nvpn | grep -q 'oifname "wg-client" ip6 daddr fd64:64::/64 counter drop'
nft list table ip nvpn_nat | grep -q masquerade
nft list table ip6 nvpn_nat6 | grep -q masquerade
ip -4 route show default dev "$WAN_INTERFACE" | grep -q '^default'
ip -6 route show default dev "$WAN_INTERFACE" | grep -q '^default'

observed_ipv4="$(curl -4fsS --max-time 12 https://api.ipify.org)"
observed_ipv6="$(curl -6fsS --max-time 12 https://api64.ipify.org)"
[[ "$observed_ipv4" == "$PUBLIC_IPV4" ]]
[[ "$observed_ipv6" == "$PUBLIC_IPV6" ]]

unbound-host -s 10.64.0.1 example.com >/dev/null

CLIENT_VERIFIED=false
if [[ "$#" -gt 0 ]]; then
  CLIENT_PUBLIC_KEY="$1"
  [[ "$CLIENT_PUBLIC_KEY" =~ ^[A-Za-z0-9+/]{43}=$ ]] || {
    echo "Invalid client public key format." >&2
    exit 3
  }
  latest_handshake="$(wg show wg-client latest-handshakes | awk -v key="$CLIENT_PUBLIC_KEY" '$1 == key {print $2}')"
  [[ "$latest_handshake" =~ ^[0-9]+$ ]] || {
    echo "No WireGuard handshake was recorded for this client." >&2
    exit 4
  }
  now="$(date +%s)"
  age=$((now - latest_handshake))
  (( age >= 0 && age <= 180 )) || {
    echo "The client's latest WireGuard handshake is older than 180 seconds." >&2
    exit 5
  }
  CLIENT_VERIFIED=true
fi

jq -n \
  --arg provider "Hetzner Cloud" \
  --arg location "$CITY, $COUNTRY" \
  --arg endpoint "$PUBLIC_IPV4:51820" \
  --arg publicIPv6 "$PUBLIC_IPV6" \
  --argjson clientTunnelVerified "$CLIENT_VERIFIED" \
  '{
    status: (if $clientTunnelVerified then "client_tunnel_verified" else "server_checks_passed_client_not_tested" end),
    provider: $provider,
    location: $location,
    endpoint: $endpoint,
    publicIPv6: $publicIPv6,
    clientTunnelVerified: $clientTunnelVerified
  }'
