# Set up an N-VPN private server

This guide describes the private-server flow that matches the Lantern-derived N-VPN native client. It replaces the former WireGuard/Hetzner gateway instructions, which are no longer part of this project.

## 1. Build the server package

1. Open the N-VPN GitHub repository.
2. Select **Actions → N-VPN Lantern/Radiance native client**.
3. Run the workflow from the `main` branch.
4. Wait for the **Build N-VPN private server** job to succeed.
5. Download the `nvpn-private-server-linux` artifact and copy it to a Linux VPS you control.

The workflow builds software only. It does not provision a server or incur cloud charges.

## 2. Prepare your VPS

Use a supported Linux distribution with systemd, root/sudo access and TUN support. Confirm that the provider enables `/dev/net/tun`.

Configure the provider firewall to allow:

- TCP 80 for ACME HTTP-01 certificate validation.
- TCP 443 for the server manager's HTTPS API.
- TCP and UDP 51820 for the default data-plane listener.

Restrict SSH to your administrator IP/CIDR. The installer intentionally does not change your provider firewall or flush the host firewall.

## 3. Install and start

Extract the artifact, enter its directory and run:

```sh
sudo ./install-private-server.sh
sudo systemctl status nvpn-server-manager nvpn-box
```

On first startup, the manager creates server state, starts the data plane and writes a one-time administrator token and invite link to the system journal.

Retrieve the credentials over a trusted SSH session:

```sh
sudo journalctl -u nvpn-server-manager.service -n 80 --no-pager
```

Keep both values secret. Do not post them publicly.

## 4. Add the server in N-VPN

Install the N-VPN Android or desktop build from the corresponding successful GitHub Actions run. Open the private invite link beginning with `nvpn://private-server` on that device. The native N-VPN client should receive the invitation and import the private-server profile.

## 5. Verify before sharing

Confirm both systemd services are healthy, the HTTPS certificate is valid, the VPS provider firewall is correct, and a client device can connect and pass traffic. Test disconnect/reconnect and verify that DNS behaves as expected on the client.

## Important boundaries

This setup creates one operator-managed private server. It does not create a public country list or a global N-VPN fleet. Each VPS has its own provider costs, jurisdiction, security responsibilities and traffic policy. Do not advertise it as a zero-log or independently audited service without evidence.
