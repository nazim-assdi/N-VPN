# N-VPN Lantern-compatible edition

N-VPN is incorporating the upstream **Lantern v11.0.1** open-source client and its Radiance networking engine as a pinned source dependency.

## Upstream source

- Project: https://github.com/getlantern/lantern
- Pinned release: `v11.0.1`
- Pinned commit: `00623a7997d0b22aa2a34fb5a8951523eac143c9`
- Networking backend: https://github.com/getlantern/radiance
- Radiance version required by this release: `v0.0.0-20261204115831-de2b85ca3838`
- Radiance commit pinned in `third_party/radiance`: `de2b85ca383875771fb9ece0396f9af6ac6ecc66`
- Upstream license: GNU GPL-3.0
- Upstream Radiance license: GNU GPL-3.0

The complete upstream source is mounted as the Git submodules `third_party/lantern` and `third_party/radiance`. Their commits are pinned together so the Go modules match the selected Lantern release. Initialize them with:

```sh
git submodule update --init --recursive
```

The upstream project is large and has a separate Flutter/Go native build. It is intentionally not copied into N-VPN's small Tauri project tree as thousands of unrelated files.

## Why the full source is being reused

The upstream client already implements the following systems:

- Native TUN-based routing with sing-box and Radiance.
- WireGuard, Shadowsocks, Hysteria2, VLESS, AnyTLS, AmneziaWG and other transports supported by its integrated engine.
- Adaptive server probing and route/transport selection.
- Smart Routing and Full Tunnel.
- Application and website split tunneling, with include/exclude policies.
- User/private server onboarding and server selection.
- Personal proxy sharing and Action Mode.
- Usage statistics and DNS-based ad blocking.
- Native Android, iOS, Windows, macOS and Linux integrations.

The N-VPN product still needs its own compatible service/control-plane, verified server registry, provisioning, account policies and secure enrollment. The upstream's private production endpoints, account services, Pro subscriptions, certificates, telemetry keys and signing secrets are **not** copied or reused. N-VPN must use its own infrastructure and user data.

## GPL-3.0 compliance

The upstream client and Radiance are GPL-3.0. Any distributed N-VPN build that is based on or incorporates those covered works must comply with GPL-3.0, retain upstream copyright and license notices, mark our modifications and provide the corresponding source and build instructions to recipients. The app must provide an accessible legal-notices screen linking to the full license.

Do not remove upstream copyright or license text. Do not ship the Lantern name, logo, app icon, update endpoints, account APIs or private service credentials as N-VPN branding/services. N-VPN branding assets must be original.

## Build requirements

The upstream developer guide pins Flutter 3.50.1, declares the required Go toolchain in `third_party/lantern/go.mod`, and pins gomobile/gobind in its Makefile. The build workflow reads the Go version from that module file rather than choosing a newer one. The user's 8 GB Windows PC is not a good choice for building every platform locally; use GitHub Actions as the build host.

See `third_party/lantern/README-dev.md` after initializing the submodule for exact platform build steps.

## Current integration status

This commit pins the complete upstream source tree and records the license boundary. It does **not** claim that N-VPN already has Lantern's production server network or that every upstream feature is connected to N-VPN's own backend. The next integration stage is an N-VPN server adapter for Radiance, followed by platform builds and real-tunnel tests.
