# N-VPN

**N-VPN is the Lantern native VPN client, rebranded and packaged as an N Tech application.**

This repository now has one client codebase: the pinned Flutter client from [getlantern/lantern](https://github.com/getlantern/lantern), together with its matching [Radiance](https://github.com/getlantern/radiance) networking runtime. The old React/Tauri application, separate WireGuard-only mobile applications and custom legacy backend have been removed from the active project.

## What is N-VPN now?

- The same upstream Lantern client UI, connection flows and networking engine from the pinned Lantern source revision.
- N-VPN product name, app icon, package/bundle identifiers, URI scheme (`nvpn://`) and isolated background-service names.
- The upstream native platform projects for Android, Windows, Linux, macOS and iOS.
- The matching Radiance daemon and native tunnel integration.
- An optional self-hosted private-server manager built from the corresponding Lantern server-manager and lantern-box source.

This is a source-based N-VPN rebrand of the pinned open-source client. It is not an official Lantern release and does not use Lantern's production account, subscription, configuration or telemetry API endpoints. Product-facing behavior remains based on the pinned upstream release unless changed in the N-VPN overlay.

## Source layout

The client source is kept as an explicit Git submodule so the upstream revision and GPL notices remain traceable:

- `third_party/lantern`: Flutter client and native platform projects.
- `third_party/radiance`: native Go tunnel/runtime.
- `third_party/lantern-server-manager`: optional private-server control plane.
- `third_party/lantern-box`: optional sing-box data plane.
- `scripts/lantern`: N-VPN identity, URL-isolation, packaging and regression-test overlay.
- `infra/lantern`: private-server systemd units and installer.
- `docs`: N-VPN integration, privacy, terms and private-server instructions.

Clone the complete source, including all four pinned components:

```bash
git clone --recurse-submodules https://github.com/nazim-assdi/N-VPN.git
cd N-VPN
git submodule update --init --recursive
```

The source pins are intentional. Do not update a submodule independently without checking compatibility and updating the regression tests.

## Build packages

Open **Actions** in this repository and run the **N-VPN Lantern/Radiance native client** workflow.

The workflow verifies source pins and the N-VPN overlay, then builds:

- Windows native client and N-VPN installer.
- Android APK.
- Linux DEB package.
- Linux private-server package.

The separate **N-VPN Lantern/Radiance Apple clients** workflow builds an unsigned macOS app and an iOS simulator build. Signed macOS/iOS distribution requires the developer's own Apple signing credentials.

Build outputs are published as GitHub Actions artifacts for the corresponding run. A passing source-overlay test does not by itself prove that a device can connect to a production VPN server; install the platform artifact and test an actual tunnel separately.

## Servers and availability

N-VPN does **not** currently operate a public global server fleet, public country directory, account service or subscription backend. Lantern's production service URLs are redirected to reserved `.invalid` hosts in the N-VPN build. A working public VPN service requires N-VPN-operated servers and control-plane infrastructure to be separately deployed and verified.

You can build and deploy the optional private-server manager to a Linux VPS that you control. Start with [Private server setup](docs/FIRST_GATEWAY_SETUP.md) and read the [server manager guide](docs/PRIVATE_SERVER_MANAGER.md). Running GitHub Actions builds does not create or pay for a VPS.

## Licensing

The pinned upstream Lantern, Radiance, lantern-server-manager and lantern-box components are GPL-3.0 projects. Their upstream license and copyright notices must be retained. Distributed builds must comply with GPL-3.0, including providing the corresponding source and applicable build materials. N-VPN's own icon and product identity do not remove those obligations.

N-VPN is an independent rebrand, not an official Lantern product. See [the integration and source-pin notes](docs/LANTERN_FORK_INTEGRATION.md).
