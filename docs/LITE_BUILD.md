# N-VPN Lite

## Free-first client

N-VPN Lite disables in-app purchase initialization and store product lookups. Client-side Pro gates, renewal warnings and purchase prompts are removed from the Lite UI. Manual location selection is enabled in the client.

This does not bypass quota or authorization rules at a remote server. The VPN profile issuer remains responsible for its own access decisions.

## Android Lite package

The Android workflow builds a release APK containing only arm64-v8a. Older 32-bit ARM-only devices are not supported by this Lite APK. Release mode and ABI filtering remove debug overhead and duplicate native libraries.

## Enable Always-on VPN

1. Install and launch N-VPN Lite, then grant Android's VPN permission.
2. Open Android **Settings → Network/Connections → VPN → N-VPN Lite**.
3. Enable **Always-on VPN**.
4. Optionally enable **Block connections without VPN** for OS-level lockdown.

The app is marked as Always-on capable and restores the previously saved profile on Android's unmarked system start. Android Settings controls Always-on and lockdown; a normal app cannot silently enable them.

## Connection speed

Smart Location selects among the N-VPN private servers imported on this device. It cannot show countries where no VPS has been deployed. Actual speed depends on the VPS, distance, congestion, route and the user's network.

## N-VPN server locations

The app does not use Lantern's hosted public server catalogue. Import a node from an N-VPN Server Manager instance you own or are authorized to use. Each VPS appears as one private location. Deploy nodes in additional regions to offer more locations; see [the N-VPN server quick start](NVPN_SERVER_QUICK_START.md).
