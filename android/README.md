# N-VPN Android client

This is a native Android WireGuard client built on the official embeddable WireGuard tunnel library. The device generates its own WireGuard keypair; the private key is never sent to the node API. The operator enrolls only the public key and returns a one-time profile containing the assigned IP, Entry peer key and PSK.

## Build

Requires Android SDK 35, JDK 17, Gradle 8.9 and internet access to Maven Central.

    gradle --no-daemon -p android assembleDebug

The CI workflow builds this APK on every change under backend/, android/ or infra/. Release builds enable R8 minification/resource shrinking; signing keys must be stored in a protected release pipeline, never committed.

## First-time pairing

1. Install N-VPN, open it and generate a device keypair.
2. Copy the displayed public key to the VPN operator over an authenticated channel.
3. The operator enrolls it through the private Entry node API and returns the JSON profile once.
4. Paste the profile into the app and validate/save. The app checks that the profile public key matches the local keypair and encrypts the private key/profile using an Android Keystore AES-256-GCM key.
5. Grant Android VPN permission. In Android VPN settings, choose N-VPN, enable Always-on VPN, and enable Block connections without VPN.
6. Return to N-VPN and connect. The app checks Android's actual Always-on/lockdown state before starting the WireGuard tunnel.

The app does not silently change the system-wide lockdown setting. Android owns that user-controlled setting.

## Current platform scope

- Native WireGuard tunnel to the Entry node.
- The Entry-to-Exit relay hop is separately secured by Rosenpass and WireGuard PSK exchange on the Linux servers.
- This build routes only IPv4 0.0.0.0/0 through one WireGuard peer. The official WireGuard Android GoBackend applies its own kill-switch behavior for one peer with a default route, and the app also requires Android Always-on plus Block connections without VPN. The tunnel profile does not configure IPv6; verify on physical Android devices that IPv6, DNS, WebRTC and network changes remain blocked as expected before advertising leak protection.
- Root/debugger/test-key checks are advisory risk signals, not reliable proof of device integrity. Play Integrity attestation and stronger tamper-response policy remain release tasks.
- API certificate pinning is not added: this build does not call a public enrollment API. The node management API is loopback-only and reached by the operator through SSH/private management.
- No production signed APK, signing key, or device test has been generated in this repository session.
