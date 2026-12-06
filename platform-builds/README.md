# N-VPN cross-platform builds

## Outputs

The repository now builds the following platform packages through GitHub Actions:

| Platform | Build artifact |
|---|---|
| Windows 10/11 x64 | NSIS setup .exe and MSI |
| macOS Apple Silicon + Intel | Universal .dmg |
| Linux x64 | AppImage and Debian .deb |
| Android | Native WireGuard debug APK |
| iOS | Unsigned iOS Simulator .app archive |

## Build on your own machine

Install Node.js 24+, Rust stable and the platform dependencies listed in the Tauri v2 prerequisite guide. Then:

    npm install
    npm run desktop:icons
    npm run desktop:build

On macOS, initialise and build the iOS simulator target:

    npm run ios:init
    npm run ios:simulator

The existing Android native app has its own Gradle project:

    gradle --no-daemon -p android assembleDebug

## Important feature boundary

The Windows, macOS, Linux and iOS Tauri targets currently package the N-VPN control-panel UI. They are not a native WireGuard tunnel implementation on those platforms. The dashboard deliberately keeps its Connect control disabled until a real VPN backend/server registry is configured.

The Android APK is a separate native WireGuard tunnel client, but it also needs a provisioned Entry/Exit service and an operator-issued enrollment profile. It is not connected to a live VPN fleet in this repository.

The iOS artifact is a simulator build without Apple signing; it cannot be installed on a physical iPhone. Physical-device distribution and App Store submission need an Apple Developer account, registered Bundle ID, Network Extension capability, provisioning profile and signing certificate. No signed IPA is claimed.

Desktop packages are unsigned. macOS distribution outside the App Store normally requires Developer ID signing and notarization; Windows public distribution should use code signing. See the official Tauri build and signing guidance:
- https://v2.tauri.app/distribute/pipelines/github/
- https://v2.tauri.app/distribute/sign/ios/
