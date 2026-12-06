# N-VPN platform security testing

This document separates automated checks from real-device release verification. A passing CI run is evidence for the tested runner and test topology only; it is not a penetration test or proof that a deployed VPN fleet is secure.

## Automated CI

Workflow: .github/workflows/nvpn-platform-security-tests.yml

### Linux

The tests/platform/linux-killswitch-netns.sh script extracts the actual nftables policy and privileged shell script from src-tauri/src/autoconnect.rs. It applies the extracted policy only inside a disposable Linux network namespace; it never installs rules on the CI host.

The test creates a simulated WireGuard interface (nvpn0), two independent simulated physical interfaces, and IPv4/IPv6 endpoints. It checks:

- Loopback and tunnel-interface traffic are permitted.
- Unmarked IPv4 and IPv6 traffic on the physical interface is silently dropped.
- TCP and UDP DNS probes to physical IPv4 and IPv6 resolvers are dropped.
- The WireGuard packet mark (51820) remains an allowed outer-transport exception.
- When the simulated tunnel interface goes down, physical IPv4/IPv6 and DNS traffic remain blocked.
- When the default route changes to a second physical interface, physical traffic remains blocked.
- The privileged shell script parses and the systemd unit templates retain the required kill-switch-before-network and tunnel-requires-kill-switch ordering.

The namespace test validates the production firewall policy, not a real WireGuard handshake, NetworkManager handover, system boot, or systemd service execution after reboot.

### Windows

The tests/platform/windows-wireguard-service.ps1 script downloads the pinned official WireGuard MSI, verifies its Authenticode signature, and installs a temporary tunnel using a documentation-only, deliberately unreachable peer (192.0.2.1). It exercises the same WireGuard tunnel-service name and Service Control Manager startup modes used by the desktop adapter.

The test checks service creation and running state while the peer is offline, demand/automatic startup-mode changes, service restart, and full-tunnel IPv4/IPv6 routes. Where the runner has working public connectivity, it adds more-specific host routes through the original physical adapter and probes direct TCP and UDP DNS egress. This bypasses the WireGuard split-default routes so that the Windows Filtering Platform kill-switch must block the probes. If a baseline probe or physical host route cannot be established on the hosted runner, that individual egress check is reported as inconclusive, not passed.

The disposable tunnel and temporary host routes are removed in the script's cleanup block. The Windows CI test does not reboot the hosted VM or simulate a real Wi-Fi-to-mobile hotspot handover.

## Important Disconnect distinction

There are two different cases:

1. **Unexpected tunnel/peer loss while the guard remains enabled.** The Linux namespace test and Windows offline-peer test exercise this fail-closed case.
2. **The user presses Disconnect in the current desktop app.** The current Linux stop action stops both nvpn-tunnel.service and nvpn-killswitch.service. The Windows adapter removes the WireGuard tunnel service, which also removes the tunnel's WireGuard-managed filtering state. Normal networking is therefore restored after an intentional Disconnect. Do not describe this manual-disconnect behavior as “internet remains blocked without VPN”.

The Auto-connect setting controls boot startup; it is not a separate persistent “block all networking when disconnected” lock. A future persistent-lock mode would need a separate user-visible unlock action and a separately managed firewall lifecycle on Windows and Linux.

## Physical-device release checklist

Run this only on a dedicated test machine with local console access and a known recovery route. Do not test firewall lockout on a remote-only production machine.

For a real enrolled profile and a real Entry/Exit deployment:

1. Enable Auto-connect and confirm the Linux kill-switch/tunnel units or Windows WireGuard tunnel service are set to automatic startup.
2. Reboot the machine. Confirm the tunnel service starts and the VPN connection is restored before ordinary application traffic is allowed.
3. With the tunnel connected, verify the public IPv4 address belongs to the Exit gateway. Verify IPv6 also exits through the Exit gateway; where the deployment does not provide working IPv6 egress, confirm IPv6 is blocked rather than using the physical ISP route.
4. Query DNS through the configured Exit resolver and capture DNS traffic on the physical interface. No ordinary DNS query should leave through the physical interface.
5. Block the Entry endpoint or stop the Entry peer without pressing the app's Disconnect button. Confirm IPv4, IPv6, TCP and DNS all fail closed while the Kill Switch remains enabled.
6. Restore the peer and confirm the tunnel recovers without a physical-interface fallback.
7. Switch from Ethernet to Wi-Fi, or Wi-Fi to a mobile hotspot. Repeat the public-IP, DNS and IPv6 checks while the network changes and after reconnection.
8. Repeat after sleep/resume and after a system network-service restart.
9. Separately test the app's intentional Disconnect behavior and confirm the UI clearly communicates whether ordinary networking is being restored.

Record OS version, WireGuard version, network type, test endpoints, packet-capture evidence, and the exact CI run URL. Do not publish a “leak-free” or production-security claim until these physical-device checks pass on every supported platform and the Entry/Exit servers are independently verified.
