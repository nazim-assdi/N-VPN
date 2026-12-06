# N-VPN platform builds

The CI workflow produces only these packages:

| Platform | Package |
|---|---|
| Android | Debug APK |
| Windows x64 | NSIS EXE and MSI |
| Linux x64 | AppImage and DEB |

macOS and iOS builds are intentionally not part of this release pipeline.

## Runtime prerequisites

**Windows:** The N-VPN EXE installer includes the official WireGuard for Windows 1.1.1 MSI. It verifies the MSI signature in CI and silently installs the signed tunnel service and Wintun driver if WireGuard is not already present. Connecting or enabling Auto-connect requires Windows administrator approval. The N-VPN installer itself is unsigned and may trigger SmartScreen.

**Linux:** The DEB declares `wireguard-tools`, `nftables`, `policykit-1` and `resolvconf` as dependencies. AppImage users must install those packages from their distribution repositories before enabling a system tunnel.

**Android:** The APK is sideloadable. The user must approve Android's Always-on VPN and Block connections without VPN settings once. The app reflects their actual state and registers a WireGuard backend callback to restore the encrypted profile when Android starts the Always-on VPN service.

## Auto-connect and system kill switch

**Windows:** The installed WireGuard tunnel is registered as a Windows service. When Auto-connect is enabled, the service starts automatically at boot and WireGuard's full-tunnel firewall rules block ordinary traffic outside the tunnel. N-VPN also registers its desktop window to launch at user sign-in.

**Linux:** N-VPN installs a root-owned WireGuard profile, an nftables output kill switch, and two systemd services. The kill-switch service is required by `network-pre.target`; the tunnel service starts after the firewall. Auto-connect enables both services at boot. Closing the N-VPN window does not stop either service.

**Android:** Android owns both the Always-on and lockdown controls. Once the user enables them, the OS can start the WireGuard VPN service after reboot without opening the app window.

When Auto-connect is switched off, boot auto-start is removed. The active tunnel remains in place until the user presses Disconnect. Closing the desktop window does not stop an installed system tunnel.

## Important boundaries

A real VPN still needs a provisioned Entry gateway, Exit gateway, public endpoints, WireGuard keys, Rosenpass Entry↔Exit exchange, DNS, provider firewall rules and an operator-issued enrollment profile. Building an APK or desktop installer does not create those external servers.

The Windows packages are unsigned and may trigger SmartScreen/UAC prompts. The APK produced here is a debug/sideload artifact, not a Play Store-signed release. Linux AppImage/DEB artifacts are unsigned. Do not describe these builds as an audited VPN service until end-to-end routing, DNS, kill-switch and failover tests have passed on real gateways.
