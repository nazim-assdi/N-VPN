# N-VPN real location provisioning (Hetzner Cloud)

This is an opt-in deployment path for **real, N-VPN-operated WireGuard gateways**. It does not scrape or reuse another VPN provider's private endpoints. It creates a cloud server in a location, installs WireGuard, Unbound DNS and an N-VPN-only nftables forwarding policy, and provides a root-only enrollment command.

## What is available in this provider

The current Hetzner Cloud location directory exposes six cloud locations:

| Provider location | City | Country | Region |
|---|---|---|---|
| `fsn1` | Falkenstein | Germany | Europe |
| `nbg1` | Nuremberg | Germany | Europe |
| `hel1` | Helsinki | Finland | Europe |
| `ash` | Ashburn, Virginia | United States | North America |
| `hil` | Hillsboro, Oregon | United States | North America |
| `sin` | Singapore | Singapore | Asia-Pacific |

These are **provider data-center locations**, not 195 countries and not 195 separate VPN locations. A location becomes a real N-VPN gateway only after a server is created there, its cloud-init completes, IPv4/IPv6 routing and firewall checks pass, and a client tunnel handshake is verified. IP geolocation databases may report a different city or country from the provider's data-center location.

Source: https://docs.hetzner.com/cloud/general/locations/

## Cost and account requirements

Creating a server is a billable action. The provisioner deliberately requires the exact `--confirm CREATE` phrase. Selecting `all` can create six independent VPS instances and will increase the monthly bill until they are deleted. Server types and capacity may not be available in every location.

You need:
- A Hetzner Cloud account and a project with billing enabled.
- A project-scoped Hetzner Cloud API token with permission to manage servers, firewalls and SSH keys.
- An OpenSSH Ed25519 public key for administrator access.
- Your administrator's public IP/CIDR range, for example `["203.0.113.10/32"]`. Use your real fixed IP; do not open SSH to the whole Internet.

No API token, SSH key or billing account is stored in this repository. Never paste secrets into source files or chat.

## GitHub Actions setup

Add these repository secrets:
- `HCLOUD_TOKEN`: Hetzner Cloud API token.
- `NVPN_SSH_PUBLIC_KEY`: the matching OpenSSH public key.

Add this repository variable:
- `NVPN_SSH_ALLOWED_CIDRS`: a JSON array of administrator CIDRs, for example `["203.0.113.10/32"]`.

Then open **Actions → Provision N-VPN Hetzner locations → Run workflow**. The default `auto` server type selects CPX22 for Europe/Singapore and CPX21 for the US, based on the provider's current product/pricing matrix. Actual stock can change, and Hetzner remains the final authority. Start with `sin` for the Asia-Pacific seed gateway; use one location per run until its traffic and tunnel are verified. Type `CREATE` in the confirmation field. Choosing `all` is an explicit request to create six billable VPS instances.

The workflow produces an `nvpn-location-registry` artifact with the provider location, public address, server ID and a status of `provisioned-bootstrap-pending`. It does **not** label a gateway as verified merely because Hetzner returned an IP address.

## Bootstrap and enrollment

Cloud-init installs:
- WireGuard server interface `wg-client` on UDP 51820.
- Unbound resolver on the private tunnel address `10.64.0.1`.
- An N-VPN-specific nftables forwarding/NAT policy for the IPv4 and IPv6 client pools.
- IPv4/IPv6 forwarding and a systemd dependency that loads the firewall before WireGuard.
- A root-only server enrollment helper at `/usr/local/sbin/nvpn-enroll-client`.

The bootstrap intentionally refuses to complete if the provider's IPv6 default route or public IPv6 egress is unavailable. The N-VPN desktop profile requires both address families to use the tunnel.

After cloud-init completes, SSH to the server using the administrator key and generate a profile for the public key shown by the N-VPN desktop app:

```bash
sudo nvpn-enroll-client 'DEVICE_PUBLIC_KEY_FROM_NVPN' 'Nazim PC'
```

Run `sudo nvpn-verify-gateway` after cloud-init finishes. It checks the service ordering, nftables tables, public IPv4/IPv6 egress and private Unbound resolver. Once a client is connected, run `sudo nvpn-verify-gateway DEVICE_PUBLIC_KEY` to additionally require a handshake within the last 180 seconds.

The enrollment command creates a unique IPv4/IPv6 client address, generates a random WireGuard preshared key, adds the peer to the live WireGuard interface, securely persists the peer configuration, and prints the enrollment JSON accepted by the desktop app. The JSON contains a one-time PSK: keep it private and import it directly into N-VPN Settings. It is not a .conf file and it is not suitable for public logs or tickets.

## Important architecture/security limitations

- This stage provisions **single-hop** gateways. It does not turn on Double-Hop, obfuscation, Rosenpass or post-quantum claims.
- The server's WireGuard private key and peer PSKs are stored in root-readable mode-0600 configuration on the VPS disk so the gateway survives reboots. Full-disk encryption and independent no-logs audits are not configured; do not describe these nodes as RAM-only.
- The desktop can generate its device key locally and import the enrollment JSON. A public self-service enrollment/account API is not included: exposing the server's admin API or shipping its admin token inside the client would be unsafe.
- The provisioning artifact is not yet automatically consumed by the desktop app. Do not enable `serverRegistryProvisioned` or `vpnBackendConfigured` until a trusted registry/control-plane integration is deployed and real client handshakes and egress are verified.
- Server availability, bandwidth, abuse handling, payment, DDoS protection, jurisdiction, DNS leak testing and independent security review remain operator responsibilities.
- No server is created by adding these files. No provider account or API credentials were available during repository changes.

## Local validation without creating servers

```bash
python3 infra/hetzner/provision.py --location all --dry-run
python3 -m unittest discover -s infra/hetzner -p 'test_*.py'
bash -n infra/hetzner/bootstrap.sh
bash -n infra/hetzner/enroll-client.sh
```

A dry run does not contact Hetzner and cannot incur charges.
