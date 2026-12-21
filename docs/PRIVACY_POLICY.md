# N-VPN Privacy Notice

**Status: initial development build.** This notice describes the current N-VPN source and the planned single-hop gateway flow. N-VPN does not yet operate a public VPN server fleet or central account service.

## Current development build

The N-VPN Lantern/Radiance build overlay disables Lantern's production account, configuration, subscription and telemetry API hosts by replacing them with the reserved `.invalid` domain. It does not use Lantern's servers, account service, private API credentials or subscription service.

The app's native networking engine creates device keys locally. The private key is designed to remain on the device. The existing N-VPN WireGuard enrollment flow sends only the device public key to the gateway operator; the operator returns a one-time profile containing assigned tunnel addresses and a preshared key. Treat that profile as a secret.

## When N-VPN gateways are deployed

A selected VPN gateway necessarily processes network packets and connection metadata to route traffic. The hosting provider may also process infrastructure and network metadata under its own terms and policies. DNS queries sent to the gateway's resolver are visible to that resolver.

The first N-VPN gateway design uses WireGuard, a private DNS resolver and server-side peer management. It is not an independently audited no-logs service. Do not interpret RAM-backed runtime files or firewall rules as proof that an operator or infrastructure provider cannot observe traffic metadata.

## Data and control

- Device private keys should remain on the device.
- The gateway operator receives the device public key to create a peer.
- A one-time enrollment profile contains secret tunnel configuration and must not be posted publicly.
- The current development build has no N-VPN central login/account or telemetry service.
- Future server registry, diagnostics, crash reports, billing and account features must be documented here before being enabled.

## Contact and changes

For source-code questions or privacy-policy changes, use the public project repository:

https://github.com/nazim-assdi/N-VPN
