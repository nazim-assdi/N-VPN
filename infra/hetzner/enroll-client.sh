#!/usr/bin/env bash
set -Eeuo pipefail
umask 077

usage() {
  echo "Usage: sudo nvpn-enroll-client <CLIENT_PUBLIC_KEY> <CLIENT_NAME>" >&2
  exit 2
}
[[ "$#" -eq 2 ]] || usage
if [[ "$(id -u)" -ne 0 ]]; then
  exec sudo "$0" "$@"
fi

CLIENT_PUBLIC_KEY="$1"
CLIENT_NAME="$2"
WG_CONFIG="/etc/wireguard/wg-client.conf"
LOCATION_FILE="/etc/nvpn/location.env"
LOCK_FILE="/run/lock/nvpn-enroll.lock"

[[ -s "$WG_CONFIG" && -s "$LOCATION_FILE" ]] || {
  echo "N-VPN gateway bootstrap has not completed." >&2
  exit 3
}
[[ "$CLIENT_PUBLIC_KEY" =~ ^[A-Za-z0-9+/]{43}=$ ]] || {
  echo "Invalid WireGuard public key format." >&2
  exit 4
}
[[ "$CLIENT_NAME" =~ ^[A-Za-z0-9_.\ -]{1,48}$ ]] || {
  echo "Client name may contain only letters, numbers, spaces, dots, underscores and hyphens." >&2
  exit 5
}
decoded_length="$(printf '%s' "$CLIENT_PUBLIC_KEY" | base64 -d 2>/dev/null | wc -c | tr -d ' ')"
[[ "$decoded_length" == "32" ]] || {
  echo "WireGuard public key must decode to exactly 32 bytes." >&2
  exit 6
}

source "$LOCATION_FILE"
[[ "$PUBLIC_IPV4" =~ ^([0-9]{1,3}\.){3}[0-9]{1,3}$ ]] || {
  echo "Gateway public IPv4 address is invalid." >&2
  exit 7
}

install -d -o root -g root -m 0700 /run/lock /run/nvpn
exec 9>"$LOCK_FILE"
flock -x 9

if grep -Fq "PublicKey = $CLIENT_PUBLIC_KEY" "$WG_CONFIG"; then
  echo "This device key is already enrolled at this gateway." >&2
  exit 8
fi

CLIENT_INDEX=""
CLIENT_IPV4=""
CLIENT_IPV6=""
for index in $(seq 2 65534); do
  third=$((index / 256))
  fourth=$((index % 256))
  candidate_ipv4="10.64.$third.$fourth"
  if ! grep -Fq "AllowedIPs = $candidate_ipv4/32" "$WG_CONFIG"; then
    CLIENT_INDEX="$index"
    CLIENT_IPV4="$candidate_ipv4"
    printf -v ipv6_suffix '%x' "$index"
    CLIENT_IPV6="fd64:64::$ipv6_suffix"
    break
  fi
done
[[ -n "$CLIENT_INDEX" ]] || {
  echo "No free N-VPN client address remains in the allocation pool." >&2
  exit 9
}

PSK_FILE="$(mktemp /run/nvpn/enroll-psk.XXXXXX)"
CONFIG_TMP=""
PEER_ADDED=0
PERSISTED=0
cleanup() {
  rm -f "$PSK_FILE"
  if [[ -n "$CONFIG_TMP" ]]; then rm -f "$CONFIG_TMP"; fi
  if [[ "$PEER_ADDED" -eq 1 && "$PERSISTED" -eq 0 ]]; then
    wg set wg-client peer "$CLIENT_PUBLIC_KEY" remove >/dev/null 2>&1 || true
  fi
}
trap cleanup EXIT

chmod 0600 "$PSK_FILE"
wg genpsk >"$PSK_FILE"
wg set wg-client peer "$CLIENT_PUBLIC_KEY" preshared-key "$PSK_FILE" allowed-ips "$CLIENT_IPV4/32,$CLIENT_IPV6/128"
PEER_ADDED=1

CONFIG_TMP="$(mktemp /etc/wireguard/wg-client.conf.XXXXXX)"
cp "$WG_CONFIG" "$CONFIG_TMP"
cat >>"$CONFIG_TMP" <<EOF

# N-VPN enrolled client: $CLIENT_NAME
[Peer]
PublicKey = $CLIENT_PUBLIC_KEY
PresharedKey = $(cat "$PSK_FILE")
AllowedIPs = $CLIENT_IPV4/32, $CLIENT_IPV6/128
EOF
chmod 0600 "$CONFIG_TMP"
mv "$CONFIG_TMP" "$WG_CONFIG"
CONFIG_TMP=""
PERSISTED=1

SERVER_PUBLIC_KEY="$(wg show wg-client public-key)"
PSK="$(cat "$PSK_FILE")"
LOCATION_LABEL="$CITY, $COUNTRY"

# This JSON is the enrollment payload accepted by the N-VPN desktop client.
# It contains a one-time PSK; keep the output private and do not paste it into tickets.
jq -n \
  --arg clientPublicKey "$CLIENT_PUBLIC_KEY" \
  --arg clientAddress "$CLIENT_IPV4/32" \
  --arg clientIPv6Address "$CLIENT_IPV6/128" \
  --arg dns "10.64.0.1" \
  --arg endpoint "$PUBLIC_IPV4:51820" \
  --arg serverPublicKey "$SERVER_PUBLIC_KEY" \
  --arg presharedKey "$PSK" \
  --arg location "$LOCATION_LABEL" \
  '{
    clientPublicKey: $clientPublicKey,
    clientAddress: $clientAddress,
    clientIPv6Address: $clientIPv6Address,
    dns: $dns,
    endpoint: $endpoint,
    serverPublicKey: $serverPublicKey,
    presharedKey: $presharedKey,
    allowedIPs: ["0.0.0.0/0", "::/0"],
    mtu: 1380,
    mode: "wireguard-single-hop",
    location: $location
  }'

echo "N-VPN profile generated for $CLIENT_NAME at $LOCATION_LABEL." >&2
