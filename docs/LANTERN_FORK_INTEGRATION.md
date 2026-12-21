# N-VPN Lantern-compatible native client

N-VPN includes a pinned, GPL-3.0-based native client source tree from Lantern v11.0.1 and its matching networking/server components. A build-time overlay gives the product its own N-VPN identity, app identifiers, URI scheme, service names, package names and original icon assets.

## Pinned upstream source

| Component | Source | Pinned revision | License |
|---|---|---|---|
| Flutter client | [getlantern/lantern](https://github.com/getlantern/lantern) | v11.0.1 — `00623a7997d0b22aa2a34fb5a8951523eac143c9` | GPL-3.0 |
| Native tunnel/runtime | [getlantern/radiance](https://github.com/getlantern/radiance) | `de2b85ca383875771fb9ece0396f9af6ac6ecc66` | GPL-3.0 |
| Private server manager | [getlantern/lantern-server-manager](https://github.com/getlantern/lantern-server-manager) | `6910e75ce3e76d1fc848c4b97ea07fe1a5f305e5` | GPL-3.0 |
| sing-box data plane | [getlantern/lantern-box](https://github.com/getlantern/lantern-box) | `821e13aad98104157686af4cfd8a0b45cfbd9f1d` | GPL-3.0 |

All four components are Git submodules under `third_party/`. Initialize them with:

```sh
git submodule update --init --recursive
```

The Radiance revision matches the dependency required by the pinned Lantern release. The private-server manager uses the pinned local lantern-box module, rather than resolving an unpinned replacement.

## Included client capabilities

The pinned upstream client provides the native foundations for:

- Full tunnel and Smart Routing.
- App and website split tunneling.
- Native TUN-based routing, server probing and transport selection.
- The upstream sing-box/Radiance transport stack, including WireGuard, Shadowsocks, Hysteria2, VLESS, AnyTLS and AmneziaWG support where configured by the selected runtime/profile.
- Private server onboarding, invite links and QR import.
- Usage information, DNS filtering and the upstream Action Mode/sharing flows.
- Native Flutter integrations for Android, Windows, Linux, macOS and iOS.

These are upstream client capabilities; they are not a claim that N-VPN already operates Lantern's production infrastructure or a public global server fleet.

## N-VPN identity and service isolation

`scripts/lantern/prepare_nvpn_fork.py` applies the product overlay to the pinned source checkout during CI. The changes include:

- Android application ID `com.ntech.nvpn` and the `nvpn` app scheme.
- Windows `nvpn.exe`, a separate `NVpnSvc` service identity, N-VPN install/data paths and a registered `nvpn://` invite handler.
- Linux `nvpn` app/package identity, `nvpnd` daemon and N-VPN desktop URI handler.
- Apple bundle/group identifiers with Lantern-specific signing team and associated-domain entitlements removed; builds still need the developer's own Apple signing setup.
- N-VPN app, tray and platform icon assets generated from the original N-VPN vector mark.
- N-VPN invite URLs in the form `nvpn://private-server?... `.

The upstream account/configuration/Pro/telemetry service URLs are redirected to reserved `.invalid` hosts. N-VPN does not reuse Lantern account endpoints, subscription credentials, production keys, certificates or update service.

The old Tauri/WireGuard client remains a separate application path in this repository. The Lantern-derived Flutter native client is being built as a separate N-VPN-branded client; its screens have not yet been merged into the old Tauri UI.

## Build and validation

Run the **N-VPN Lantern/Radiance native client** workflow in GitHub Actions. The workflow:

1. Checks out all four pinned source revisions.
2. Applies the identity/service/API isolation overlay to the actual source tree.
3. Runs regression tests for registry paths, Inno template braces and quoting, Windows service names/paths, Linux package/service identities, Apple identifiers/entitlements, the private-server scheme and N-VPN URL isolation.
4. Renders the final Windows Inno Setup script and checks that all template placeholders are expanded.
5. Builds the private server binaries, Android APK, Linux DEB and Windows native client/installer.

A successful overlay gate proves the source preparation and template tests passed; it does not itself prove that each native platform build or a live VPN tunnel has passed. Check each platform job and install/test its artifact separately.

## Private server versus public locations

The private-server manager is for a Linux VPS that the user owns or administers. Its package contains `nvpn-server-manager`, `nvpn-box`, systemd units and an installation script. A server generates an N-VPN invite/QR code that opens in the Lantern-derived N-VPN client.

This is not a public N-VPN country directory. N-VPN still needs its own deployed public server fleet, registry/control-plane, account policy, provisioning and production connection-config service before it can show trusted global locations by default.

The legacy WireGuard-only client and this private-server profile are distinct connection paths. The private-server manager's default generated profile is a sing-box/Shadowsocks profile, so it must be imported by the Lantern-derived client engine rather than the old WireGuard-only client.

## GPL-3.0 obligations

The upstream components listed above are GPL-3.0. Distributed builds based on those works must retain upstream copyright and license notices, identify modifications and provide the corresponding source and build instructions as required by GPL-3.0. The source workflow preserves the license files; the lantern-box pinned tree omits a standalone license file, so the build workspace carries an unmodified GPL-3.0 text from the Lantern upstream checkout alongside its upstream source.

Do not remove upstream notices, rebrand the upstream source history, or represent the N-VPN build as Lantern's official app. N-VPN artwork and service credentials must remain its own.
