# N-VPN platform builds

The CI workflow produces only these packages:

| Platform | Package |
|---|---|
| Android | Debug APK |
| Windows x64 | NSIS EXE and MSI |
| Linux x64 | AppImage and DEB |

macOS and iOS builds are intentionally not part of this release pipeline.

## Auto-connect and system kill switch

**Windows:** The installed WireGuard tunnel is registered as a Windows service. When Auto-connect is enabled, the service starts automatically at boot and WireGuard's full-tunnel firewall rules block ordinary traffic outside the tunnel. N-VPN also registers its desktop window to launch at user sign-in.

**Linux:** N-VPN installs a root-owned WireGuard profile, an nftables output kill switch, and two systemd services. The kill-switch service is required by `network-pre.target`; the tunnel service starts after the firewall. Auto-connect enables both services at boot. Closing the N-VPN window does not stop either service.

**Android:** The user must approve Android's Always-on VPN and Block connections without VPN settings once. The app reflects their actual state and registers a WireGuard backend callback to restore the encrypted profile when Android starts the Always-on VPN service.

## Important boundaries

A real VPN still needs a provisioned Entry gateway, Exit gateway, public endpoints, WireGuard keys, Rosenpass Entry↔Exit exchange, DNS, provider firewall rules and an operator-issued enrollment profile. Building an APK or desktop installer does not create those external servers.

Windows packages are unsigned and may trigger SmartScreen/UAC prompts. The APK produced here is a debug/sideload artifact, not a Play Store-signed release. Linux AppImage/DEB artifacts are unsigned. Do not describe these builds as an audited VPN service until end-to-end routing, DNS, kill-switch and failover tests have passed on real gateways.
