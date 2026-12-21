# N-VPN Privacy Notice

**Development status:** N-VPN is an independent N Tech rebrand of the pinned Lantern native client. This notice describes the current source/build configuration, not a claim that a public N-VPN VPN service is already operating.

## Client source and network services

The N-VPN app is built from the pinned Lantern Flutter client and its Radiance native networking runtime. The product overlay redirects the upstream account, configuration, Pro/subscription and telemetry API constants to reserved `.invalid` hosts. It does not use Lantern's production account credentials, subscription service, signing certificates or update infrastructure.

N-VPN has not yet deployed its own public account service, global server registry, subscription service or public VPN fleet. Therefore, this development build must not be described as a production global VPN service.

## VPN traffic and server operators

When you connect through a VPN server, that server and its hosting provider necessarily process network traffic and connection metadata needed to deliver the connection. DNS requests sent to a resolver may be visible to that resolver. A self-hosted N-VPN server is controlled by the person or organization operating the VPS, not by N Tech unless N Tech explicitly operates that server.

Do not assume that a server is zero-log, RAM-only, independently audited, censorship-proof or post-quantum secure unless those claims are separately implemented and verified.

## Local device and credentials

Keep private tunnel keys, invite links, administrator tokens and server configuration private. A server invite or profile may contain credentials that allow a device to connect. Do not post these values in public issues, repositories or chat rooms.

The app's actual permissions and operating-system VPN indicators should be reviewed on the device before enabling a connection. The privacy characteristics of a connection also depend on the selected server, its resolver and the hosting provider.

## Changes and contact

The privacy notice will be updated before N-VPN enables its own account, diagnostics, crash reporting, billing, analytics or public server-registry services.

Source and policy updates: https://github.com/nazim-assdi/N-VPN
