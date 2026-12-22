# N-VPN private server quick start

N-VPN Lite uses the pinned open-source Lantern Server Manager and its sing-box data plane. Radiance imports the manager's authenticated `/api/v1/connect-config` response as a local server entry. This is the compatible self-hosted server path for N-VPN Lite.

## Requirements

- An Ubuntu 22.04/24.04 or Debian VPS you own or are authorized to administer.
- A public IPv4 address, root access, systemd and `/dev/net/tun`.
- Provider firewall access for TCP 80, TCP 443, and TCP + UDP 51820.
- At least one VPS per country/region you want to show in the N-VPN location picker.

## Deploy

1. In N-VPN GitHub Actions, open a successful **N-VPN Lite native client** run and download the `nvpn-private-server-linux` artifact.
2. Extract the ZIP on your VPS and enter its extracted directory.
3. Open the required provider firewall ports listed above.
4. Run `sudo ./install-private-server.sh`.
5. Check both services:

```bash
sudo systemctl status nvpn-server-manager nvpn-box
sudo journalctl -u nvpn-server-manager.service -n 80 --no-pager
```

The manager prints a one-time admin invite beginning with `nvpn://private-server?`. Keep this link and its access token secret; it grants control of the server.

## Add it in N-VPN

Open the `nvpn://` invite link on a device with N-VPN Lite installed. The app imports the Shadowsocks/sing-box profile from the manager's HTTPS API and saves it locally. The location picker will then show this private server. Repeat deployment in other regions to add more locations; Smart Location chooses among saved nodes.

## TLS and firewall notes

The server manager obtains a short-lived Let's Encrypt certificate for the server IP through HTTP-01 on TCP 80 and serves its API over HTTPS on TCP 443. Keep TCP 80 reachable for certificate issuance and renewal. N-VPN's systemd units do not alter the cloud-provider firewall.

## Important

- N-VPN does not provide free public country nodes. A location appears only after a real server has been deployed and imported.
- Never share the admin invite, root token or private API URL publicly. Use the N-VPN private-server UI to create per-user invites when sharing access.
- The server operator is responsible for OS updates, firewall rules, access control, traffic policy and VPS charges.
- The included upstream components retain their GPL-3.0 notices. Follow the license requirements when modifying or redistributing the binaries.
