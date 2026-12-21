# N-VPN native client — Lantern source integration

N-VPN now uses the pinned Lantern Flutter client as its **only application codebase**. The former parallel React/Tauri UI, independent WireGuard-only Android/iOS client, custom Go node API and legacy Hetzner deployment path are no longer part of the active project.

## Upstream source pins

| Component | Source | Revision | License |
|---|---|---|---|
| Native client | [getlantern/lantern](https://github.com/getlantern/lantern) | v11.0.1 — `00623a7997d0b22aa2a34fb5a8951523eac143c9` | GPL-3.0 |
| Tunnel/runtime | [getlantern/radiance](https://github.com/getlantern/radiance) | `de2b85ca383875771fb9ece0396f9af6ac6ecc66` | GPL-3.0 |
| Private-server manager | [getlantern/lantern-server-manager](https://github.com/getlantern/lantern-server-manager) | `6910e75ce3e76d1fc848c4b97ea07fe1a5f305e5` | GPL-3.0 |
| sing-box data plane | [getlantern/lantern-box](https://github.com/getlantern/lantern-box) | `821e13aad98104157686af4cfd8a0b45cfbd9f1d` | GPL-3.0 |

All components are pinned Git submodules under `third_party/`. Clone with `--recurse-submodules` or run:

```sh
git submodule update --init --recursive
```

The pinned Lantern release and Radiance revision are checked by CI before packaging.

## Product identity

`scripts/lantern/prepare_nvpn_fork.py` applies the N-VPN product overlay to the checked-out upstream source during CI. It updates:

- Android application ID `com.ntech.nvpn`, app label `N-VPN` and URI scheme `nvpn`.
- Windows executable, installer metadata, service identity `NVpnSvc`, install paths and URI registration.
- Linux executable/package/desktop identity `nvpn`, background daemon `nvpnd` and URI handler.
- macOS/iOS bundle and URL-scheme identities; upstream signing team and associated-domain entitlements are removed.
- N-VPN app, tray, Android and Apple icons generated from the original vector asset at `assets/nvpn.svg`.
- Private-server invite links using `nvpn://private-server`.

The upstream product's source and networking behavior are retained except for the explicit N-VPN identity, packaging and service-isolation changes described above. Internal source package names may remain upstream names where changing them would break generated bindings or native integration.

## Service isolation

The N-VPN overlay redirects Lantern's account/configuration/Pro and telemetry API constants to reserved `.invalid` hosts and points product links/update feeds at N-VPN placeholders. N-VPN does not reuse Lantern production credentials, signing certificates, account services, subscriptions or update infrastructure.

Because no N-VPN public service backend is deployed, this repository should not be presented as operating a global VPN fleet or a production login/subscription service. The optional private-server manager is for a VPS owned or administered by the operator.

## Native builds

Run the **N-VPN Lantern/Radiance native client** workflow to validate the overlays and build Windows, Android, Linux and private-server artifacts. Run **N-VPN Lantern/Radiance Apple clients** for unsigned macOS and iOS simulator builds. A signed Apple release requires the distributor's own Apple developer credentials.

A successful overlay test confirms that source pinning and product changes passed their tests. It is not equivalent to an end-to-end test of a live VPN tunnel, DNS leak protection, kill switch or production server.

## GPL-3.0

The upstream components are GPL-3.0. Keep upstream license files, copyright notices and modification notices. When distributing binaries, comply with the license's corresponding-source and build-material requirements. The build overlay preserves the upstream license files; for lantern-box, CI places an unmodified GPL-3.0 license text from the pinned Lantern source beside the component because its pinned tree has no standalone license file.

N-VPN is an independent product rebrand and is not endorsed by or represented as the official Lantern application.
