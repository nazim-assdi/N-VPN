# N-VPN: first real gateway setup

This guide takes N-VPN from a source build to one real, single-hop WireGuard gateway. It uses the Hetzner Cloud provisioner already included in this repository.

> **Important:** the repository does not contain live VPN servers. The six entries in `infra/hetzner/locations.json` are provider data-centre choices, not active N-VPN endpoints. A real gateway exists only after a VPS is created and the checks below pass. Provisioning creates a billable server.

## What this first release supports

- Native WireGuard tunnel on the Windows, Linux and Android clients.
- One real gateway in one provider location (start with Singapore for Asia-Pacific).
- Local device key generation; only the public key is sent to the operator.
- Server-side address allocation, one-time WireGuard PSK, and a device-bound JSON enrollment profile.
- IPv4 and IPv6 full-tunnel routes, private Unbound DNS, NAT, and a host-input firewall that only exposes DNS to VPN clients.
- Client kill-switch support through the operating system settings / service integration described in the app.

This first gateway is **single-hop**. Do not enable or advertise multi-hop, AmneziaWG/obfuscation, a RAM-only disk, zero-log guarantees, or post-quantum tunnel security on the basis of this deployment. Those require separate deployed and independently checked services.

## 1. Prepare the cloud account and SSH key

Create a Hetzner Cloud project with billing enabled. Create a project API token with permission to manage servers, firewalls and SSH keys.

On Windows PowerShell, generate a dedicated Ed25519 administrator key:

```powershell
ssh-keygen -t ed25519 -f "$env:USERPROFILE\.ssh\nvpn_admin" -C "nvpn-admin"
Get-Content "$env:USERPROFILE\.ssh\nvpn_admin.pub"
```

Get the public IPv4 address from which you will administer the server:

```powershell
$adminCidr = (Invoke-RestMethod https://api.ipify.org).Trim() + "/32"
$adminCidr
```

Use a stable IP if possible. If it changes, update the cloud firewall / allowlist before trying SSH again. Do not allow SSH from `0.0.0.0/0`.

## 2. Add GitHub Actions secrets

In the GitHub repository, open **Settings → Secrets and variables → Actions**.

Create these **repository secrets**:

- `HCLOUD_TOKEN`: your Hetzner project API token.
- `NVPN_SSH_PUBLIC_KEY`: the complete contents of `nvpn_admin.pub` (public key only).

Create this **repository variable**:

- `NVPN_SSH_ALLOWED_CIDRS`: a JSON array containing your admin CIDR, e.g. `["198.51.100.25/32"]`. Replace the example with the real value printed by PowerShell.

Never put the API token or SSH private key in the repository, issue tracker, app, or chat.

## 3. Create the first gateway

Open **Actions → Provision N-VPN Hetzner locations → Run workflow**.

Choose:
- Location: `sin` (Singapore).
- Server type: `auto`.
- Confirm provisioning: type exactly `CREATE`.

This creates one billable VPS. Do not choose `all` for the first deployment: that can create six separate billable servers.

When the workflow succeeds, download the `nvpn-location-registry` artifact. The entry will initially be marked `provisioned-bootstrap-pending`; a public IP returned by the provider is not proof that the VPN is ready.

## 4. Verify the gateway

Use the public IPv4 address from the artifact:

```powershell
ssh -i "$env:USERPROFILE\.ssh\nvpn_admin" root@YOUR_GATEWAY_IPV4
```

Cloud-init may still be running after the VPS first becomes reachable. Wait until it completes, then run:

```bash
sudo nvpn-verify-gateway
```

The command must finish successfully. It verifies the gateway firewall, WireGuard service, DNS resolver, IPv4/IPv6 default routes and public egress. If IPv6 routing or egress is unavailable, bootstrap deliberately refuses to mark the node ready.

## 5. Build / install the N-VPN client

Use the latest successful **N-VPN cross-platform packages** GitHub Actions run for this commit:
- Windows: `nvpn-windows-x64` (NSIS installer).
- Linux: `nvpn-linux-x64` (AppImage and DEB).
- Android: `nvpn-android-debug` (debug APK; not a Play Store release).

Install and open the app. In **Settings → Device identity**, generate a device key. Copy the **public key** only. The private key is generated and stored locally by the client.

For Android, grant the VPN permission and enable **Always-on VPN** and **Block connections without VPN** in Android VPN settings before relying on lockdown.

## 6. Enroll the device and import its profile

From a trusted SSH session on the gateway, run:

```bash
sudo nvpn-enroll-client 'PASTE_DEVICE_PUBLIC_KEY' 'Nazim PC'
```

The command prints a JSON enrollment profile containing the device public key, assigned IPv4/IPv6 addresses, DNS, server public key and a one-time preshared key. Treat the JSON as a secret. Do not save it to a public repository, issue, ticket, or ordinary log.

Copy the JSON privately, return to N-VPN **Settings → VPN location & profile**, paste it into the enrollment box and choose **Import & validate profile**. The app checks that the profile belongs to the locally generated device key.

Return to the tunnel screen and connect.

## 7. Verify actual client traffic

After connecting:
- Check that the tunnel state says Connected.
- Open `https://api.ipify.org` and `https://api64.ipify.org` from the client. They should show the gateway's egress addresses, not the local ISP's.
- Test DNS resolution while connected.
- Test a tunnel interruption and confirm that the OS kill switch / Android lockdown prevents ordinary traffic from escaping outside the VPN.
- From the gateway, run `sudo nvpn-verify-gateway 'DEVICE_PUBLIC_KEY'` to confirm a recent WireGuard handshake.

A successful server-side check alone does not prove the client is working. Keep the gateway private until client traffic and fail-closed behavior have been tested from more than one network.

## 8. Operations and removal

- Add one gateway at a time. Confirm capacity, cost, support and traffic limits with the provider.
- Enroll each device with its own WireGuard key. Never reuse one device's private key on another device.
- For a lost device, remove the peer from the gateway and revoke its access before issuing a replacement profile.
- To stop cloud charges, remove the VPS and its related resources in the Hetzner Cloud console. Deleting the GitHub workflow artifact does not delete the VPS.

## Current deployment boundary

The client builds and source-level tests can pass while no production gateway exists. The public registry/control plane is not yet deployed, so the app does not automatically discover or self-enroll into a fleet of countries. This initial private deployment uses a trusted operator to issue a profile. The Go two-hop/Rosenpass node API is a separate Entry/Exit deployment path and is not enabled by this single-hop Hetzner seed gateway.
