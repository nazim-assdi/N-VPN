# N-VPN

**N-VPN is the N Tech VPN app built from the pinned Lantern native client and Radiance networking runtime.**

The project keeps one native client codebase for Android, Windows, Linux, macOS and iOS. The Lite overlay removes purchases and Lantern cloud catalogue dependencies, focuses the interface on N-VPN's self-hosted private servers, applies original N-VPN artwork and colours, and builds smaller release packages.

## What Lite changes

- N-VPN product identity, package labels, nvpn:// links and original artwork for launcher, adaptive launcher, tray, notification, splash and desktop resources.
- Client-side Pro/upgrade prompts and subscription expiry/renewal notices are disabled. Store payment listeners and product lookups are not started.
- Manual server selection and other client-side gated features are available without an in-app purchase.
- Android packages are release-mode, ARM64-only APKs, avoiding a debug universal APK with duplicated 32-bit and 64-bit native libraries.
- Android system Always-on VPN starts restore the saved profile; Android Settings still controls whether Always-on and lockdown are enabled.
- The built-in Smart Location continues to select the fastest available measured server automatically.

**Server-side limits still apply.** This is a client-side free-first build, not a replacement for the service that issues server profiles. A server or provider can still enforce bandwidth, location, account or quota rules. N-VPN does not currently operate a public global server fleet or its own account/billing control plane.

## Source layout

- third_party/lantern: Flutter client and native platform projects.
- third_party/radiance: native Go tunnel/runtime.
- third_party/lantern-server-manager: optional self-hosted server manager.
- third_party/lantern-box: optional sing-box data plane.
- scripts/lantern: N-VPN identity, feature gates, Always-on integration, icon generation and regression tests.
- assets/nvpn.svg: original N-VPN artwork used to generate product icons.

Clone with all pinned submodules:

```bash
git clone --recurse-submodules https://github.com/nazim-assdi/N-VPN.git
cd N-VPN
git submodule update --init --recursive
```

## Tauri Lite (Windows)

A separate lightweight Windows desktop client lives in the tauri-lite folder. It uses a Tauri 2 + Rust shell and keeps the pinned Go/Radiance engine as a Windows service. The dedicated **N-VPN Tauri Lite Windows x64** Actions workflow builds the installer.

Android is not packaged by this workflow. Its Kotlin VpnService, foreground notification and TUN handoff must be completed before publishing an Android build.

## Build packages

Open **Actions → N-VPN native client** and run the workflow. It builds the ARM64 Android release APK, Linux DEB, Windows installer and private-server binaries. The Apple workflow creates an unsigned macOS app and an iOS simulator artifact; signed Apple distribution requires the distributor's own developer credentials.

Download the installable packages from the corresponding successful Actions run. Passing source-overlay tests is not the same as testing a live VPN connection.

## Free VPN providers

The Lantern-derived Flutter client and the Windows Tauri Lite client both have a **Free VPN providers** directory. Proton VPN Free supports importing a standard WireGuard `.conf` into N-VPN; see [the setup and DNS limitation guide](docs/FREE_VPN_PROVIDERS.md). Windscribe Free, PrivadoVPN Free and hide.me Free are shown as external-app/provider shortcuts because their current free tiers do not provide the static manual profiles needed for direct N-VPN import.

## Android Always-on

Install N-VPN, launch it and grant Android's VPN permission. Then open **Android Settings → Network/Connections → VPN → N-VPN** and enable **Always-on VPN**. For stricter fail-closed behavior, optionally enable **Block connections without VPN**. Android may block ordinary network access while the VPN is unavailable, so test this setting on the networks you use.

The app is eligible for Android Always-on startup and restores the saved profile when Android starts the VPN service. A normal app cannot silently switch the OS setting on.

## Servers

The private-server manager can be built for a Linux VPS that you own or administer. It does not provision a VPS, open provider firewalls or create a public global server network. Read docs/FIRST_GATEWAY_SETUP.md and docs/PRIVATE_SERVER_MANAGER.md.

## Licensing

The pinned upstream Lantern, Radiance, lantern-server-manager and lantern-box sources are GPL-3.0 projects. Their copyright and license notices must be retained. Binary distributions must comply with GPL-3.0, including applicable corresponding-source and build-material requirements. N-VPN's icon and product name do not remove those obligations.

N-VPN is an independent rebrand, not an official Lantern release. See docs/LANTERN_FORK_INTEGRATION.md.