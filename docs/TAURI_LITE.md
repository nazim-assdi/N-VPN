# N-VPN Tauri Lite

Tauri Lite is a separate Windows desktop client. It uses a small Vite interface
and a Tauri 2 / Rust shell while retaining the pinned Go/Radiance network core.

## Windows architecture

- The Tauri WebView hosts the N-VPN Lite UI.
- Rust commands launch nvpnctl with JSON requests over stdin. Server URLs are
  not passed as process command-line arguments.
- nvpnctl uses the pinned Radiance IPC client to call the local Windows
  named-pipe API. The bridge converts imported WireGuard `.conf` values to a
  sing-box WireGuard endpoint and sends it through Radiance's JSON importer.
- nvpnd is built from the same pinned Radiance source and installed as the
  NVpnSvc Windows service by the NSIS installer hook.
- The interface displays the actual engine status and does not simulate
  connected state.

Supported UI operations are status, server list, connect, disconnect, import
supported profile URLs, import a standard WireGuard `.conf` file, remove a
profile and open the free-provider directory in the system browser.

The provider directory distinguishes profiles that can be imported directly
(Proton VPN Free WireGuard) from plans that must run in their own official app
(Windscribe Free, PrivadoVPN Free and hide.me Free). The N-VPN client does not
combine another app's tunnel or unlock provider subscriptions.

## Build

The dedicated N-VPN Tauri Lite Windows x64 Actions workflow runs the existing
N-VPN overlay regression tests, builds nvpnd and nvpnctl from the pinned
Radiance submodule, and creates the Windows NSIS installer.

Build requirements: Node.js 24, Rust stable, Go selected from the Radiance
go.mod, the Windows C/C++ toolchain and NSIS.

## Android status

No Android APK is produced by this workflow. Android needs a native Kotlin
VpnService implementation, foreground-notification lifecycle, TUN descriptor
handoff and a bridge to the mobile Radiance runtime. A Tauri-only screen or
browser preview is not an operational VPN client and is intentionally not
packaged as one.