# N-VPN Private Server

The N-VPN private-server package is based on the pinned Lantern Server Manager and lantern-box components, with N-VPN product identity and an `nvpn://private-server` invite scheme.

## What it provides

- A self-hosted VPN server on a Linux VPS you own or administer.
- A server manager with HTTPS management and a one-time administrator token.
- Private invite links and QR codes for adding a server to the N-VPN client.
- A sing-box-based data plane packaged as `nvpn-box`.
- N-VPN systemd units and an installation helper.

This is a private, self-hosted server. It is not a public N-VPN global server fleet or country directory.

## Pinned components

| Component | Revision | License |
|---|---|---|
| Lantern client | v11.0.1 | GPL-3.0 |
| Radiance runtime | `de2b85ca383875771fb9ece0396f9af6ac6ecc66` | GPL-3.0 |
| Lantern Server Manager | `6910e75ce3e76d1fc848c4b97ea07fe1a5f305e5` | GPL-3.0 |
| Lantern Box | `821e13aad98104157686af4cfd8a0b45cfbd9f1d` | GPL-3.0 |

The original upstream license and copyright notices must be retained. N-VPN branding and product-facing metadata are separate from the upstream source notices.

## VPS requirements

The initial installer targets a Linux VPS with systemd and TUN support. You need:

- Public IPv4 address and root/sudo access.
- `/dev/net/tun` enabled by the hosting provider.
- Provider firewall access for TCP 80, TCP 443 and TCP/UDP 51820.
- Enough memory, CPU and bandwidth for your intended users.

Restrict SSH to your administrator network. Configure the cloud-provider firewall before inviting users. The installer does not create a VPS, open the provider firewall, or wipe the host firewall.

## Build and install

Run **Actions → N-VPN Lantern/Radiance native client** and download the `nvpn-private-server-linux` artifact from a successful run. The artifact contains the server-manager and data-plane binaries, systemd service units, installer and required license notices.

On the VPS, extract the package and run:

```sh
sudo ./install-private-server.sh
sudo systemctl status nvpn-server-manager nvpn-box
```

On first startup, the manager generates initial server state and writes a one-time administrator token and N-VPN invite link to its service journal. Retrieve them only through a private, trusted SSH session:

```sh
sudo journalctl -u nvpn-server-manager.service -n 80 --no-pager
```

Treat the administrator token and invite link as credentials. Do not paste them into public issues, source files, shared logs or public chat.

Open the `nvpn://private-server` invite from a device with the N-VPN native client installed. The private-server flow and imported profile are handled by the Lantern-derived N-VPN client.

## Operations

- Manager state is stored under `/var/lib/nvpn-server`.
- Data-plane configuration is stored under `/etc/nvpn-box`.
- Back up configuration and credentials using a secure method.
- Revoke access for lost or unwanted devices using the manager.
- Deleting the VPS does not erase invite links or credentials already copied to other devices.

## Limitations

- This package does not deploy or operate public N-VPN servers.
- There is no N-VPN public country registry, account service or billing backend deployed by this repository.
- GitHub Actions builds binaries; it does not create or pay for a VPS.
- Do not claim zero logs, RAM-only operation, censorship-proof routing or post-quantum protection without separate implementation and verification.
