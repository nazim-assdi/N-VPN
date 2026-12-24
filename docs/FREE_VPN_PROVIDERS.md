# Free VPN providers in N-VPN

Updated: 2026-12-24

N-VPN can import a provider profile only when that provider supplies a compatible third-party configuration under its plan terms. The provider shortcuts in the app open the provider's own free-plan page; N-VPN does not collect provider passwords or impersonate those services.

## Proton VPN Free — import into N-VPN

Proton documents downloading WireGuard configuration files from the account portal. Its guide explains that free-plan accounts can generate a `.conf` file, with fewer selectable VPN options than paid plans. Proton Free has no data cap, one simultaneous device, and access to servers in ten countries; the free service may assign a server from its free pool.

1. Create or sign in to a free account at [Proton VPN Free](https://protonvpn.com/free-vpn).
2. Open the [Proton account portal](https://account.protonvpn.com/) and go to **Downloads → WireGuard configuration**.
3. Generate and download a `.conf` profile.
4. Open N-VPN → **Add / import server profiles** (Flutter) or **Servers → Add server** (Tauri Lite).
5. Enter a label such as `Proton Netherlands`, paste the full text of the `.conf` file into the import field, and import it.

The configuration includes a private WireGuard key. Treat the whole file as a password: do not post it in chats, issues, screenshots, or public storage. Importing the file stores a local tunnel profile in N-VPN. The Flutter client and the Tauri Lite Windows client both understand this import format.

**DNS limitation:** this N-VPN importer currently maps the WireGuard interface address and peer fields, but it does not apply the `DNS =` line from the provider's file. The device's existing DNS policy may therefore differ from the provider app's DNS behavior. Check DNS routing/leaks after connection and do not rely on this profile for sensitive use until verified. Keep the provider's official app available as a fallback.

Official instructions: [Proton WireGuard configuration files](https://protonvpn.com/support/wireguard-configurations) and [Proton Free plan](https://protonvpn.com/support/proton-vpn-plans).

## Free plans that currently require the provider's own app

These links are included as shortcuts, not as N-VPN server entries. The current free plans do not offer an equivalent static manual configuration flow for importing into N-VPN:

| Provider | Free-plan allowance (provider terms may change) | N-VPN use |
|---|---|---|
| [Windscribe Free](https://windscribe.com/features/use-for-free) | 10 GB/month with a confirmed email (2 GB without); free servers in 10 countries | Use Windscribe's own app. Custom configurations are not part of the free tier. |
| [PrivadoVPN Free](https://www.privadovpn.com/freevpn/) | 10 GB of full-speed data every 30 days; after the full-speed allowance, free access may be limited | Use PrivadoVPN's own app. Its manual WireGuard/OpenVPN generator is for Premium users. |
| [hide.me Free](https://hide.me/en/free-vpn) | Unlimited data, one device at a time, free locations | Use hide.me's own app. Its dynamic WireGuard flow is app-based; static WireGuard configuration is Premium-only. |

Provider offers and restrictions can change. Check each provider's own free-plan and support pages before creating an account.

## What N-VPN does not do

- It does not unlock paid subscriptions or bypass a provider's quotas, account checks, or server-side restrictions.
- It does not receive free server locations automatically from a provider; only a successfully imported profile appears in N-VPN's server list.
- It does not turn a browser/device location into a VPN server.
- A provider shortcut opening a separate app is not the same as routing that app's traffic through N-VPN.
