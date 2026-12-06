# N-VPN enterprise security deployment requirements

## Current repository state

The current application is a browser-based React/Vite control-panel prototype. The country directory, hostnames, public keys, exit IP values and built-in bridge entries are sample data, not a live VPN fleet. The UI does not create a host-level tunnel. Do not distribute generated sample profiles or advertise production-grade, zero-log, RAM-only, multi-hop or post-quantum protection until the deployment items below are implemented and independently tested.

## Cryptography

- Use a maintained native WireGuard implementation for the tunnel data plane. WireGuard provides ChaCha20-Poly1305 authenticated encryption and a Noise-based handshake; do not label a conventional pre-shared key as post-quantum protection.
- Use X25519 key pairs generated from a cryptographically secure random source. Never use deterministic fallbacks. Keep private keys and PSKs out of logs, analytics, URLs, crash reports and source control.
- Use OpenVPN with AES-256-GCM only where that is the selected and correctly configured protocol. Do not claim AES-GCM is an inner encryption layer merely because a UI option is selected.
- For a post-quantum hybrid, deploy and configure Rosenpass (or a reviewed ML-KEM-based integration) on both peers. Define downgrade prevention, key rotation, peer authentication and recovery before enabling the UI flag.
- Confirm PFS and rekeying behavior against the actual deployed tunnel implementation; a client profile generator alone cannot provide it.

## Multi-hop routing

Deploy and independently provision entry and exit relays. The entry must forward only into the exit tunnel, the exit must perform controlled egress, and firewall/routing policy must prevent direct fallback. Use separate keys and restrict peer AllowedIPs. Add automated tests that kill either hop and verify that traffic cannot escape through the physical interface.

## Kill switch, DNS and IPv6

- Android: use the native VPN service with Always-on VPN and the system "Block connections without VPN" setting where supported.
- Windows, macOS and Linux: install persistent firewall policy before tunnel activation; default-deny outbound traffic except the authenticated tunnel endpoint and explicitly required boot/local-network exceptions.
- Route IPv4 and IPv6 deliberately. If IPv6 is unsupported, block it at the OS firewall rather than only hiding IPv6 routes in a profile.
- Force DNS through a resolver reachable only inside the tunnel. Test DNS, WebRTC, IPv6, reconnect, sleep/wake, captive portal and network-switch cases.

## API and application hardening

- Serve the web UI and API over HTTPS. Enable HSTS at the edge, strict Content-Security-Policy, X-Content-Type-Options: nosniff, a restrictive Referrer-Policy and a deliberate Permissions-Policy.
- For native applications, pin the API's SPKI/public-key identity with a documented overlap/rotation strategy. Do not attempt certificate pinning in browser JavaScript.
- Android release builds: enable R8/minification, strip debug symbols, protect secrets server-side, use Play Integrity as a risk signal, and implement root/debugger/tamper checks with a safe failure policy. Treat these as defense-in-depth, not unbreakable protection.
- Keep signing keys and API credentials in CI secret storage. Require dependency scanning, code review, reproducible release artifacts and an SBOM.

## Server hardening and privacy

- Use a signed, immutable boot image; run runtime state on tmpfs; disable swap, hibernation, core dumps and persistent packet/session logs. Verify the whole process by inspecting storage and reboot behavior.
- Apply kernel security updates, minimal packages, least privilege, systemd sandboxing, seccomp, AppArmor/SELinux, SSH key-only access, nftables and restricted management networks.
- Use upstream DDoS scrubbing/protection and capacity controls. Host firewall rules do not mitigate all volumetric attacks.
- Define a no-traffic-logs policy and audit it technically. Keep only the minimum operational security events, with retention periods and access controls documented.
- Perform external penetration tests, configuration audits, DNS/IPv6 leak tests and multi-hop failover tests before production claims.

## Release gate

A capability must remain disabled in src/core/deploymentStatus.ts until the implementation is deployed, verified on every supported platform and backed by test evidence. A green UI badge must never be used as a substitute for verification.
