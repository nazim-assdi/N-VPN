# N-VPN production node deployment (two-hop, fail-closed)

This directory contains a Linux reference deployment for one Entry node and one Exit node. It is not a cloud account or a running VPN fleet. Configure real provider IPs, firewall ingress, operator keys and DNS before using it.

## Packet path

Android WireGuard client -> Entry: wg-client -> Entry: wg-exit -> Exit: wg-exit -> Internet

- Client-to-Entry is standard WireGuard with a per-client random 256-bit WireGuard PSK.
- Entry-to-Exit uses a separate WireGuard peer whose PSK is continuously exchanged by Rosenpass. Both ends run the matching Rosenpass exchange service.
- Entry applies IPv4 (10.64.0.0/16) and IPv6 ULA (fd64:64::/64) source-policy routes to table 100 via wg-exit.
- Entry nftables drops any client-forwarded packet that does not leave through wg-exit. If the exit tunnel disappears, client traffic is dropped rather than sent directly to the Entry node WAN.
- Exit performs IPv4 NAT and IPv6 NAT66 for only the assigned client pools. NAT66 requires a working public IPv6 default route from the Exit provider. DNS is intended to bind on Exit at 10.64.0.1.

The node API refuses client enrollment unless WireGuard interfaces, the policy route, Entry firewall, Rosenpass service and a recent Entry-to-Exit handshake are healthy. It binds to loopback only; manage it over SSH or a private management channel. It is an operator API, not a public client endpoint.

## Topology and address plan

| Component | Address |
|---|---|
| Client IPv4 pool | 10.64.0.0/16 |
| Client IPv6 ULA pool | fd64:64::/64 |
| Exit resolver | 10.64.0.1/32 on Exit wg-exit |
| Entry client-facing interface | wg-client, UDP 51820 |
| Entry-to-Exit IPv4 transit | Entry 10.65.0.2/30, Exit 10.65.0.1/30 |
| Entry-to-Exit IPv6 transit | Entry fd65:65::2/126, Exit fd65:65::1/126 |
| Exit WireGuard listener | UDP 51821 |
| Entry policy table | 100, default device wg-exit |

Allocate unique public IPs/hostnames and keys. Do not use the example DNS name or keys in source control.

## Install prerequisites (Ubuntu/Debian)

Install from supported OS repositories: WireGuard tools, nftables, iproute2, systemd, Go 1.23+ for building the API, and Unbound on Exit. Install Rosenpass from its official, verified release/package channel and verify its signature/checksum according to its release instructions. Do not curl a random install script.

## WireGuard interfaces

1. Create server private keys with umask 077; wg genkey > /run/nvpn/entry.wg.key and derive public keys with wg pubkey. Do this independently on Entry and Exit. Never commit the files.
2. Configure Entry wg-client from templates/wg-client.conf.example.
3. Configure Entry wg-exit from templates/wg-exit-entry.conf.example; set the real Exit public endpoint and public key. Keep Table=off so server management traffic does not inherit the VPN route.
4. Configure Exit wg-exit from templates/wg-exit-exit.conf.example; set its real private key and Entry peer public key.
5. Enable both interfaces with systemd/wg-quick and allow only required UDP ports at the provider firewall. Do not expose the node API to the Internet.

Entry's wg-exit peer must allow 0.0.0.0/0 and ::/0; Exit's peer back to Entry must allow 10.65.0.2/32, 10.64.0.0/16, fd65:65::2/128 and fd64:64::/64. This makes Exit route client-subnet IPv4 and IPv6 replies back through Entry. Configure a provider public IPv6 address/default route on Exit; the Exit firewall script deliberately refuses to enable dual-stack egress without it.

## Entry routing and anti-fallback firewall

After the interfaces are up, run as root:

    sudo env NVPN_CLIENT_IF=wg-client NVPN_EXIT_IF=wg-exit bash infra/scripts/configure-entry-routing.sh

The script creates only its own named nftables table and rule-priority/table pair. Inspect existing policy routing first; the script refuses if priority 100 or table 100 is already occupied. Do not run on a production server without console/out-of-band recovery access.

## Exit NAT and firewall

Run as root with the real public/WAN interface. Configure the provider firewall separately for the intended WireGuard and Rosenpass UDP ports:

    sudo env NVPN_EXIT_IF=wg-exit NVPN_WAN_IF=eth0 bash infra/scripts/configure-exit-firewall.sh

This creates dedicated N-VPN IPv4/IPv6 forwarding and NAT tables. The script refuses to run unless the Exit WAN has an IPv6 default route. The provider firewall must also permit UDP 51821 and the chosen SSH/management path. Keep host input policy under your existing firewall manager.

## DNS on Exit

Install Unbound and use templates/unbound-nvpn.conf.example. Bind only to 10.64.0.1, allow only 10.64.0.0/16, and keep recursion inaccessible from public WAN. On the Exit host firewall, allow UDP and TCP port 53 only from 10.64.0.0/16 arriving on wg-exit to local address 10.64.0.1; never expose port 53 on the WAN. Verify DNS resolution from an enrolled client before enabling production enrollment.

## Rosenpass (Entry <-> Exit)

Generate a separate Rosenpass keypair on each server into /run/nvpn/rosenpass (tmpfs) by running sudo bash infra/scripts/prepare-rosenpass-keys.sh on each node. Exchange public key files out-of-band; never exchange secret keys. Open UDP port 9999 between Entry and Exit at the provider firewalls. Copy systemd/nvpn-rosenpass@.service to /etc/systemd/system/ and create the instance environment file under /run/nvpn/rosenpass/. Set local secret/public key files, remote public key file, a numeric remote Rosenpass IP:port, WireGuard device, WireGuard peer key and peer AllowedIPs for the exact topology. Do not hard-code the remote WireGuard endpoint on the responding side; WireGuard learns it from the authenticated handshake. Start the unit at both ends.

Rosenpass's peer wireguard mode directly installs the exchanged secret as the WireGuard PSK. Use numeric peer IP addresses for the low-level peer endpoint in the current CLI mode; test the exact invocation against the installed version. The upstream manual documents the command syntax: https://rosenpass.eu/docs/rosenpass-tool/manuals/rosenpass/. The N-VPN unit template is a starting point; check it against the installed Rosenpass version's --help and manual before enabling it.

The Rosenpass process rekeys periodically. Keep clocks synchronized and monitor service restarts, stale WireGuard handshakes and key-exchange failures.

## Runtime-only secrets and RAM-backed state

Install infra/scripts/prepare-ram-runtime.sh as /usr/local/libexec/nvpn-prepare-ram-runtime, install infra/systemd/nvpn-ram-runtime.service under /etc/systemd/system/, then enable it with systemctl enable --now nvpn-ram-runtime.service. This oneshot unit runs before the WireGuard interfaces and node API. State and per-client PSK files live under /run/nvpn, which is normally tmpfs on systemd Linux. A reboot intentionally removes these runtime files; clients must be re-enrolled from the trusted operator provisioning process. For persistent fleet management, use a properly secured external control plane/secret manager—do not silently move PSKs into ordinary logs or unencrypted disk and still call the node diskless.

This script does not turn the OS root filesystem into a diskless image. Full RAM-only infrastructure additionally needs a signed immutable boot image, verified swap/core-dump/hibernation policy, measured boot, and provider/storage audit.

## Build and start the local node API

    cd backend
    go test ./...
    go build -trimpath -ldflags="-s -w" -o /usr/local/bin/nvpn-node ./cmd/nvpn-node

Create /etc/nvpn/node-api.env mode 0600 from infra/node-api.env.example. Set a random 48+ character operator token, Entry public endpoint, exact Exit WireGuard peer public key, correct interfaces and the Rosenpass systemd unit name. Install infra/systemd/nvpn-node-api.service. The service binds to 127.0.0.1:8088 and refuses enrollment unless both WireGuard interfaces, the Entry policy route/firewall, a non-empty Exit peer PSK, a fresh Entry-to-Exit handshake and the local Rosenpass unit are ready.

Operator enrollment (run on Entry, locally or through an SSH port-forward; never expose this API publicly):

    umask 077
    export NVPN_ADMIN_TOKEN='the-secret-from-node-api.env'
    CLIENT_PUBLIC_KEY='copied-from-the-device'
    curl --fail --silent --show-error \
      -H "Authorization: Bearer $NVPN_ADMIN_TOKEN" \
      -H "Content-Type: application/json" \
      --data "$(printf '{"publicKey":"%s","name":"android-device"}' "$CLIENT_PUBLIC_KEY")" \
      http://127.0.0.1:8088/v1/clients

Deliver the returned JSON to the user over an authenticated private channel. The PresharedKey is a one-time credential. The client private key is not part of this response and stays on Android.

List enrolled public keys and assigned addresses with GET /v1/clients. Revoke a device with DELETE /v1/clients?publicKey=<public-key>, using the same Authorization header. Do not place the admin token or returned PSK in shell history, chat, analytics or logs.

An operator may call the API locally, through SSH port forwarding, with the admin bearer token. A returned client PSK is shown once; never paste it into a public issue or browser telemetry. The API accepts only a client's public key—the client private key must be generated and kept on the device.

## Android kill switch

Install the native Android client from android/. After granting VPN permission, open Android VPN settings and enable Always-on VPN and Block connections without VPN for N-VPN. Android owns this lockdown setting; the app does not silently change system settings. The client refuses a connection until Always-on and lockdown are detected. Test airplane mode, Wi-Fi/mobile transitions, captive portals, sleep/wake and tunnel restart.

## Release gate

Before production:
- Test client -> Entry -> Exit -> Internet from two independent networks.
- Stop wg-exit and confirm all client egress stops (no direct Entry WAN escape).
- Stop/restart Rosenpass and confirm new connections are blocked until fresh key exchange and handshake.
- Verify IPv4 and IPv6 egress both exit through the Exit gateway; stop wg-exit and confirm both families fail closed. Confirm the Exit provider IPv6 default route and NAT66 counters are working.
- Run provider firewall/DDoS tests, node hardening audit, penetration test and independent crypto review.
- Document jurisdiction, retention and operational access. Never promise “100% secure” or “zero logs” without audited evidence.
