import Foundation
import NetworkExtension
import WireGuardKit

final class PacketTunnelProvider: NEPacketTunnelProvider {
    private lazy var adapter = WireGuardAdapter(with: self) { _, message in
        NSLog("N-VPN WireGuard: %@", message)
    }

    override func startTunnel(options: [String: NSObject]?, completionHandler: @escaping (Error?) -> Void) {
        let rawConfig: String
        do {
            guard let stored = try SecureTunnelStore.load(account: "wg-profile") else {
                completionHandler(PacketTunnelError.profileUnavailable)
                return
            }
            rawConfig = stored
        } catch {
            completionHandler(error)
            return
        }

        let tunnelConfiguration: TunnelConfiguration
        do {
            tunnelConfiguration = try TunnelConfiguration(fromWgQuickConfig: rawConfig, called: "N-VPN")
        } catch {
            completionHandler(error)
            return
        }

        adapter.start(tunnelConfiguration: tunnelConfiguration) { error in
            completionHandler(error)
        }
    }

    override func stopTunnel(with reason: NEProviderStopReason, completionHandler: @escaping () -> Void) {
        adapter.stop { error in
            if let error {
                NSLog("N-VPN WireGuard stop error: %@", error.localizedDescription)
            }
            completionHandler()
            #if os(macOS)
            exit(0)
            #endif
        }
    }
}

private enum PacketTunnelError: LocalizedError {
    case profileUnavailable
    var errorDescription: String? {
        "The encrypted N-VPN tunnel profile is missing or invalid."
    }
}
