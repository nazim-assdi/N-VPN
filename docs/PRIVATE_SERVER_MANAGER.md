# N-VPN Private Server Manager

This is the self-hosted counterpart to Lantern's Private Server feature. It uses pinned GPL-3.0 upstream code with N-VPN product identity and an N-VPN invite URL scheme.

## Included

- A private server on a Linux VPS you own or administer.
- An N-VPN invite link and QR code using the nvpn://private-server scheme.
- TLS-protected server management and a one-time administrator token.
- Per-user access tokens/share links and server-side revocation.
- A sing-box based data plane using the nvpn-box binary.
- N-VPN systemd units and an installation helper.

This is a private, self-hosted server. It is not a public N-VPN global server fleet.

## Pinned open-source components

| Component | Revision | Licence |
|---|---|---|
| Lantern client | v11.0.1 | GPL-3.0 |
| Radiance daemon | de2b85ca383875771fb9ece0396f9af6ac6ecc66 | GPL-3.0 |
| Lantern Server Manager | 6910e75ce3e76d1fc848c4b97ea07fe1a5f305e5 | GPL-3.0 |
| Lantern Box data plane | 821e13aad98104157686af4cfd8a0b45cfbd9f1d | GPL-3.0 |

The upstream license and copyright notices are retained. N-VPN branding, app identifiers, daemon names, package metadata and the private-server invite scheme are changed. Do not remove upstream notices or GPL terms.

## VPS requirements

Use a separate Linux VPS for the first private server. The initial setup targets Ubuntu/Debian with systemd and TUN support.

The server needs:
- A public IPv4 address.
- /dev/net/tun enabled by the cloud provider.
- Root access for installation and service management.
- Provider firewall access for TCP 80 (ACME HTTP-01 certificate validation), TCP 443 (HTTPS management API), and TCP/UDP 51820 (VPN data plane).
- Adequate memory, CPU and bandwidth for the number of users.

Do not co-host this with the older N-VPN WireGuard single-hop gateway on UDP 51820; ports and routing policy can conflict. Restrict SSH to your administrator IP/CIDR.

## Build

Run the N-VPN Lantern/Radiance native client workflow in GitHub Actions and download its nvpn-private-server-linux artifact. It contains:
- nvpn-box: the sing-box based data plane.
- nvpn-server-manager: the HTTPS control plane.
- nvpn-box.service and nvpn-server-manager.service.
- install-private-server.sh and upstream license notices.

The workflow pins the source revisions and uses local Go module replacements. Lantern's production account, configuration, subscription and telemetry endpoints are not used. N-VPN must use its own infrastructure.

## Install

Copy the extracted artifact to the VPS and run:

    sudo ./install-private-server.sh

The installer places binaries in /usr/local/bin, installs two systemd units, and starts the server manager. On first startup, the manager creates the server configuration, starts nvpn-box, and prints a one-time administrator token plus an N-VPN invite link/QR to its system journal.

Check service status:

    sudo systemctl status nvpn-server-manager nvpn-box

The invite and admin token are credentials. Retrieve them only in a trusted private SSH session. Do not post them to public issues, chat rooms, source files, or shared logs:

    sudo journalctl -u nvpn-server-manager.service -n 80 --no-pager

The invite uses nvpn://private-server. Open it on a device with the N-VPN Lantern-derived client installed. The client requests its connection configuration over HTTPS and imports it into the native networking engine.

## Service operation

- Private manager state is stored in /var/lib/nvpn-server.
- Data-plane config and credentials are stored under /etc/nvpn-box with root-only permissions.
- nvpn-box.service starts only after a configuration exists.
- The manager restarts the data plane after config generation or changes.
- The first user is the server administrator. Share and revoke access links only with intended users.
- Back up configuration and credentials securely. Deleting the VPS does not erase copies of already shared invite links or tokens from other people's devices.

## Firewall and TLS

The manager obtains a TLS certificate using ACME. TCP port 80 must be reachable for HTTP-01 validation and port 443 for the HTTPS API. TCP/UDP 51820 is the default data-plane port in this profile. The installer intentionally does not flush the host firewall or change the cloud-provider firewall. Apply the required rules with your VPS provider before relying on the server.

## Limitations

- This feature does not populate the global N-VPN country directory.
- N-VPN public account service, multi-node registry, billing and subscription control are not deployed.
- This private server manager is separate from the legacy N-VPN WireGuard single-hop gateway.
- Its default server profile is Shadowsocks-based, not a WireGuard peer. Use the Lantern-derived client engine and N-VPN invite URI; do not import it into the older WireGuard-only client.
- GitHub Actions only builds binaries; it does not create or pay for a VPS.
- Do not claim zero logs, RAM-only operation, censorship-proof routing or post-quantum protection without separate implementation and verification.
