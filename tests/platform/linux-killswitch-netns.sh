#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
AUTOCONNECT_SOURCE="$ROOT/src-tauri/src/autoconnect.rs"
LIB_SOURCE="$ROOT/src-tauri/src/lib.rs"
TMP="$(mktemp -d)"
NS="nvpn-ci-$$"
SERVER_PID=""
LOOPBACK_PID=""

require() {
  command -v "$1" >/dev/null 2>&1 || {
    echo "Missing required test dependency: $1" >&2
    exit 2
  }
}

cleanup() {
  set +e
  [[ -n "$SERVER_PID" ]] && kill "$SERVER_PID" 2>/dev/null
  [[ -n "$LOOPBACK_PID" ]] && kill "$LOOPBACK_PID" 2>/dev/null
  ip netns delete "$NS" 2>/dev/null
  ip link delete nvpn-wan-host 2>/dev/null
  ip link delete nvpn-vpn-host 2>/dev/null
  ip link delete nvpn-wan2-host 2>/dev/null
  rm -rf "$TMP"
}
trap cleanup EXIT

if [[ "$EUID" -ne 0 ]]; then
  echo "Run this isolated network-namespace test as root (for example: sudo bash $0)." >&2
  exit 2
fi

for dependency in bash ip nft python3; do require "$dependency"; done
[[ -f "$AUTOCONNECT_SOURCE" && -f "$LIB_SOURCE" ]] || {
  echo "Run from the repository root; native VPN source files were not found." >&2
  exit 2
}

# Extract the exact nftables policy and privileged shell script used by the
# Linux desktop adapter. The test never installs either one on the host.
python3 - "$AUTOCONNECT_SOURCE" "$TMP/policy.nft" "$TMP/root-script.sh" <<'PY'
import pathlib
import re
import sys

source = pathlib.Path(sys.argv[1]).read_text(encoding="utf-8")
root_script = re.search(r'const ROOT_SCRIPT: &str = r#"(.*?)"#;', source, re.S)
policy = re.search(
    r"cat > /etc/nvpn/nvpn-killswitch\.nft <<'NFT'\n(.*?)\nNFT",
    source,
    re.S,
)
if not root_script or not policy:
    raise SystemExit("Could not locate the production Linux root script / nftables policy")
pathlib.Path(sys.argv[2]).write_text(policy.group(1) + "\n", encoding="utf-8")
pathlib.Path(sys.argv[3]).write_text(root_script.group(1) + "\n", encoding="utf-8")

killswitch = re.search(
    r"cat > /etc/systemd/system/nvpn-killswitch\.service <<EOF\n(.*?)\nEOF",
    root_script.group(1),
    re.S,
)
tunnel = re.search(
    r"cat > /etc/systemd/system/nvpn-tunnel\.service <<EOF\n(.*?)\nEOF",
    root_script.group(1),
    re.S,
)
if not killswitch or not tunnel:
    raise SystemExit("Could not locate production systemd unit templates")
ks = killswitch.group(1)
tn = tunnel.group(1)
checks = {
    "kill switch is ordered before network-pre.target": "Before=network-pre.target" in ks,
    "kill switch is required by network-pre.target": "RequiredBy=network-pre.target" in ks,
    "tunnel requires kill switch": "Requires=nvpn-killswitch.service" in tn,
    "tunnel starts after kill switch and network-online": "After=nvpn-killswitch.service network-online.target" in tn,
    "WireGuard tunnel is a persistent oneshot": "Type=oneshot" in tn and "RemainAfterExit=yes" in tn,
    "kill-switch output chain defaults to drop": "policy drop;" in policy.group(1),
    "only the WireGuard interface is an ordinary egress exception": 'oifname "nvpn0" accept' in policy.group(1),
    "WireGuard packet mark is explicitly allowed": "meta mark 51820 accept" in policy.group(1),
}
for label, passed in checks.items():
    print(("PASS" if passed else "FAIL") + " - " + label)
if not all(checks.values()):
    raise SystemExit(1)
PY

bash -n "$TMP/root-script.sh"
grep -Fq 'FwMark = 51820' "$LIB_SOURCE" || {
  echo "FAIL - Linux WireGuard profile does not set the mark allowed by the kill switch" >&2
  exit 1
}
echo "PASS - production privileged shell script parses and WireGuard uses the allowed packet mark"

cat > "$TMP/server.py" <<'PY'
import socket
import sys
import threading
import time

addresses = sys.argv[1:]

def tcp_server(address, port, family):
    sock = socket.socket(family, socket.SOCK_STREAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    if family == socket.AF_INET6:
        sock.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 1)
        sock.bind((address, port, 0, 0))
    else:
        sock.bind((address, port))
    sock.listen(32)
    while True:
        client, _ = sock.accept()
        try:
            client.sendall(b"NVPN-TEST-OK")
        finally:
            client.close()

def udp_server(address, family):
    sock = socket.socket(family, socket.SOCK_DGRAM)
    if family == socket.AF_INET6:
        sock.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 1)
        sock.bind((address, 53, 0, 0))
    else:
        sock.bind((address, 53))
    while True:
        payload, peer = sock.recvfrom(2048)
        sock.sendto(payload, peer)

for address in addresses:
    family = socket.AF_INET6 if ":" in address else socket.AF_INET
    for port in (18080, 53):
        threading.Thread(target=tcp_server, args=(address, port, family), daemon=True).start()
    threading.Thread(target=udp_server, args=(address, family), daemon=True).start()

while True:
    time.sleep(60)
PY

cat > "$TMP/probe.py" <<'PY'
import errno
import socket
import sys

mode, address, expectation = sys.argv[1:4]
marked = len(sys.argv) > 4 and sys.argv[4] == "marked"
family = socket.AF_INET6 if ":" in address else socket.AF_INET
port = 53 if mode in ("dns-tcp", "dns-udp") else 18080
sock_type = socket.SOCK_DGRAM if mode == "dns-udp" else socket.SOCK_STREAM
sock = socket.socket(family, sock_type)
sock.settimeout(0.8)

if marked:
    # Linux SO_MARK (36) is what WireGuard sets through FwMark=51820.
    sock.setsockopt(socket.SOL_SOCKET, 36, 51820)

target = (address, port, 0, 0) if family == socket.AF_INET6 else (address, port)
success = False
try:
    if sock_type == socket.SOCK_STREAM:
        sock.connect(target)
        success = sock.recv(64).startswith(b"NVPN-TEST-OK")
    else:
        payload = b"\x12\x34\x01\x00NVPN-DNS-LEAK-PROBE"
        sock.sendto(payload, target)
        reply, _ = sock.recvfrom(2048)
        success = reply == payload
except socket.timeout:
    success = False
except OSError as exc:
    # nftables OUTPUT-hook drops may be surfaced to local UDP senders as
    # EPERM/EACCES instead of a timeout. Both are valid blocked outcomes.
    if expectation == "blocked" and exc.errno in (errno.EPERM, errno.EACCES):
        success = False
    elif expectation == "blocked":
        raise SystemExit(f"FAIL - expected a silent firewall drop, got {exc!r}")
    else:
        raise
finally:
    sock.close()

if expectation == "allowed" and not success:
    raise SystemExit(f"FAIL - expected permitted {mode} traffic to {address}")
if expectation == "blocked" and success:
    raise SystemExit(f"FAIL - traffic escaped through {address}")
print(f"PASS - {mode} to {address}: {expectation}")
PY

ip netns add "$NS"
ip netns exec "$NS" ip link set lo up

# Three independent paths: simulated physical link, simulated WireGuard tunnel,
# and a second physical link used to model Wi-Fi/mobile or Ethernet switching.
ip link add nvpn-wan-host type veth peer name wan0
ip link set wan0 netns "$NS"
ip addr add 198.18.0.1/24 dev nvpn-wan-host
ip -6 addr add 2001:db8:ffff::1/64 nodad dev nvpn-wan-host
ip link set nvpn-wan-host up
ip netns exec "$NS" ip addr add 198.18.0.2/24 dev wan0
ip netns exec "$NS" ip -6 addr add 2001:db8:ffff::2/64 nodad dev wan0
ip netns exec "$NS" ip link set wan0 up

ip link add nvpn-vpn-host type veth peer name nvpn0
ip link set nvpn0 netns "$NS"
ip addr add 10.254.0.2/24 dev nvpn-vpn-host
ip -6 addr add 2001:db8:1::2/64 nodad dev nvpn-vpn-host
ip link set nvpn-vpn-host up
ip netns exec "$NS" ip addr add 10.254.0.1/24 dev nvpn0
ip netns exec "$NS" ip -6 addr add 2001:db8:1::1/64 nodad dev nvpn0
ip netns exec "$NS" ip link set nvpn0 up

ip link add nvpn-wan2-host type veth peer name wan2
ip link set wan2 netns "$NS"
ip addr add 198.19.0.1/24 dev nvpn-wan2-host
ip -6 addr add 2001:db8:fffe::1/64 nodad dev nvpn-wan2-host
ip link set nvpn-wan2-host up
ip netns exec "$NS" ip addr add 198.19.0.2/24 dev wan2
ip netns exec "$NS" ip -6 addr add 2001:db8:fffe::2/64 nodad dev wan2
ip netns exec "$NS" ip link set wan2 up

ip netns exec "$NS" ip route replace default via 198.18.0.1 dev wan0
ip netns exec "$NS" ip -6 route replace default via 2001:db8:ffff::1 dev wan0

python3 "$TMP/server.py" \
  198.18.0.1 2001:db8:ffff::1 \
  10.254.0.2 2001:db8:1::2 \
  198.19.0.1 2001:db8:fffe::1 &
SERVER_PID=$!

ip netns exec "$NS" python3 "$TMP/server.py" 127.0.0.1 &
LOOPBACK_PID=$!

# Confirm the probes reach a real listener before introducing the firewall.
sleep 0.5
ip netns exec "$NS" python3 "$TMP/probe.py" tcp 198.18.0.1 allowed
ip netns exec "$NS" python3 "$TMP/probe.py" tcp 10.254.0.2 allowed
ip netns exec "$NS" python3 "$TMP/probe.py" tcp 2001:db8:ffff::1 allowed
ip netns exec "$NS" python3 "$TMP/probe.py" tcp 2001:db8:1::2 allowed

# Validate and load the production policy only inside the isolated namespace.
ip netns exec "$NS" nft -c -f "$TMP/policy.nft"
ip netns exec "$NS" nft -f "$TMP/policy.nft"
ip netns exec "$NS" nft list chain inet nvpn_killswitch output | grep -q 'policy drop'

ip netns exec "$NS" python3 "$TMP/probe.py" tcp 127.0.0.1 allowed
ip netns exec "$NS" python3 "$TMP/probe.py" tcp 10.254.0.2 allowed
ip netns exec "$NS" python3 "$TMP/probe.py" tcp 2001:db8:1::2 allowed
ip netns exec "$NS" python3 "$TMP/probe.py" dns-tcp 10.254.0.2 allowed
ip netns exec "$NS" python3 "$TMP/probe.py" dns-udp 10.254.0.2 allowed

ip netns exec "$NS" python3 "$TMP/probe.py" tcp 198.18.0.1 blocked
ip netns exec "$NS" python3 "$TMP/probe.py" tcp 2001:db8:ffff::1 blocked
ip netns exec "$NS" python3 "$TMP/probe.py" dns-tcp 198.18.0.1 blocked
ip netns exec "$NS" python3 "$TMP/probe.py" dns-udp 198.18.0.1 blocked
ip netns exec "$NS" python3 "$TMP/probe.py" dns-tcp 2001:db8:ffff::1 blocked
ip netns exec "$NS" python3 "$TMP/probe.py" dns-udp 2001:db8:ffff::1 blocked

# The WireGuard outer UDP transport is explicitly marked. Verify that the exact
# mark used in the native profile is permitted by the production firewall.
ip netns exec "$NS" python3 "$TMP/probe.py" tcp 198.18.0.1 allowed marked

# Simulate tunnel loss while leaving the kill switch installed and active.
ip netns exec "$NS" ip link set nvpn0 down
ip netns exec "$NS" python3 "$TMP/probe.py" tcp 198.18.0.1 blocked
ip netns exec "$NS" python3 "$TMP/probe.py" dns-udp 198.18.0.1 blocked
ip netns exec "$NS" python3 "$TMP/probe.py" tcp 2001:db8:ffff::1 blocked
ip netns exec "$NS" python3 "$TMP/probe.py" dns-udp 2001:db8:ffff::1 blocked

# Simulate switching to another physical interface and default gateway.
ip netns exec "$NS" ip route replace default via 198.19.0.1 dev wan2
ip netns exec "$NS" ip -6 route replace default via 2001:db8:fffe::1 dev wan2
ip netns exec "$NS" python3 "$TMP/probe.py" tcp 198.19.0.1 blocked
ip netns exec "$NS" python3 "$TMP/probe.py" dns-udp 198.19.0.1 blocked
ip netns exec "$NS" python3 "$TMP/probe.py" tcp 2001:db8:fffe::1 blocked
ip netns exec "$NS" python3 "$TMP/probe.py" dns-udp 2001:db8:fffe::1 blocked

echo "PASS - Linux production nftables policy: IPv4/IPv6, TCP/UDP DNS, tunnel loss and physical-interface switch"
echo "NOTE - This validates the exact firewall rules in an isolated network namespace; it does not reboot or alter the host machine."
