# N-VPN Lite native client — Lantern source integration

N-VPN Lite uses the pinned Lantern Flutter application and Radiance native networking runtime as its sole client codebase. The app is rebranded with N Tech's own identity and artwork and builds platform-native artifacts.

## Pinned source

| Component | Revision | License |
|---|---|---|
| Lantern Flutter client | v11.0.1 — 00623a7997d0b22aa2a34fb5a8951523eac143c9 | GPL-3.0 |
| Radiance tunnel/runtime | de2b85ca383875771fb9ece0396f9af6ac6ecc66 | GPL-3.0 |
| Private-server manager | 6910e75ce3e76d1fc848c4b97ea07fe1a5f305e5 | GPL-3.0 |
| sing-box data plane | 821e13aad98104157686af4cfd8a0b45cfbd9f1d | GPL-3.0 |

All are pinned submodules under third_party/. Initialize them using git submodule update --init --recursive.

## Lite changes

The source overlay in scripts/lantern/prepare_nvpn_fork.py:

- Uses N-VPN Lite labels, bundle labels, package descriptions and the nvpn:// URI scheme.
- Generates launcher, adaptive launcher, notification, tray, splash, Windows, macOS, iOS and Linux icon resources from assets/nvpn.svg.
- Turns off purchase UI/service initialization, disables Lantern cloud feature-flag/config fetches, removes account/premium prompts and presents only N-VPN private-server locations.
- Keeps the user's selected location locally rather than resetting it solely because of client-side plan status.
- Builds Android release APKs for arm64-v8a only.
- Marks app-created Android VPN service intents, so an unmarked system start can be handled as Android Always-on VPN and restore the saved profile.
- Keeps the matching Radiance runtime and private-server invite scheme.

The free-first behavior is a client change only. A remote service or profile issuer can still enforce quotas, location policy or access rules. No server-side subscription or quota policy is modified by this client overlay.

## Android Always-on

The native VPN service declares Always-on support and recognizes Android's system-started service intent. App-initiated starts carry a separate marker so they are not confused with OS-managed restarts.

The user must enable **Always-on VPN** in Android Settings. A normal app cannot silently switch the setting on. **Block connections without VPN** is optional OS-managed lockdown and may block traffic while the VPN is unavailable.

## Smaller downloads and speed

Android uses a release build instead of the previous debug APK. The Android AAR and APK include only arm64-v8a native libraries; the ARM32 APK is not produced by the Lite workflow. Release mode, ABI filtering and one architecture remove debug overhead and duplicated native libraries. Actual size is reported by the Actions run; no fixed size reduction is assumed.

Smart Location uses Radiance's automatic selection over the private servers imported from N-VPN Server Manager. There is no Lantern cloud catalogue or public N-VPN fleet in this client. Deploy a node in each region you want to offer; real speed depends on server availability, measured latency, route, congestion and server load.

## Builds

Run **N-VPN Lantern/Radiance native client** for Android ARM64, Windows installer, Linux DEB and private-server binaries. Run **N-VPN Lantern/Radiance Apple clients** for unsigned macOS and iOS simulator artifacts. Signed Apple releases need the distributor's own signing configuration.

## GPL-3.0

Retain upstream copyright/license notices and identify modifications. Distributing binaries requires compliance with GPL-3.0, including provision of corresponding source and required build materials. N-VPN Lite is an independent product rebrand, not an official or endorsed Lantern release.