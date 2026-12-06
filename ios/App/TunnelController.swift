import Foundation
import Combine
import NetworkExtension
import WireGuardKit

@MainActor
final class TunnelController: ObservableObject {
    @Published private(set) var isConnected = false
    @Published private(set) var statusText = "Not connected"

    private var manager: NETunnelProviderManager?
    private var observer: NSObjectProtocol?
    var onStatusChange: ((Bool, String) -> Void)?

    func refresh() async {
        do {
            let loaded = try await loadManager()
            manager = loaded
            isConnected = loaded?.connection.status == .connected
            statusText = isConnected ? "WireGuard tunnel active" : "Not connected"
            onStatusChange?(isConnected, statusText)
            observeStatus()
        } catch {
            statusText = error.localizedDescription
        }
    }

    func connect(wgQuickConfig: String) async throws {
        guard !wgQuickConfig.isEmpty else { throw TunnelControllerError.emptyProfile }
        let parsed = try TunnelConfiguration(fromWgQuickConfig: wgQuickConfig, called: "N-VPN")
        guard parsed.peers.count == 1 else { throw TunnelControllerError.invalidPeerCount }
        try SecureTunnelStore.save(wgQuickConfig, account: "wg-profile")

        let loaded = try await loadManager() ?? NETunnelProviderManager()
        let proto = NETunnelProviderProtocol()
        #if os(macOS)
        proto.providerBundleIdentifier = "com.ntech.nvpn.mac.packet-tunnel"
        #else
        proto.providerBundleIdentifier = "com.ntech.nvpn.ios.packet-tunnel"
        #endif
        proto.serverAddress = "N-VPN"
        proto.providerConfiguration = ["ProfileKey": "wg-profile"]
        proto.includeAllNetworks = true
        proto.excludeLocalNetworks = false
        #if os(iOS)
        if #available(iOS 16.4, *) {
            proto.excludeAPNs = false
            proto.excludeCellularServices = false
        }
        #elseif os(macOS)
        if #available(macOS 13.3, *) {
            proto.excludeAPNs = false
            proto.excludeCellularServices = false
        }
        #endif

        loaded.localizedDescription = "N-VPN"
        loaded.protocolConfiguration = proto
        loaded.isEnabled = true

        let connectOnAnyNetwork = NEOnDemandRuleConnect()
        connectOnAnyNetwork.interfaceTypeMatch = .any
        loaded.onDemandRules = [connectOnAnyNetwork]
        loaded.isOnDemandEnabled = true

        try await save(loaded)
        try await reload(loaded)
        try loaded.connection.startVPNTunnel()
        manager = loaded
        statusText = "Starting WireGuard tunnel…"
        onStatusChange?(false, statusText)
        observeStatus()
    }

    func disconnect() {
        guard let manager else { return }
        manager.isOnDemandEnabled = false
        manager.saveToPreferences { [weak self] _ in
            manager.connection.stopVPNTunnel()
            Task { @MainActor in
                self?.statusText = "Disconnecting…"
                self?.onStatusChange?(false, "Disconnecting…")
            }
        }
    }

    func wipe() {
        disconnect()
        SecureTunnelStore.remove(account: "wg-profile")
        SecureTunnelStore.remove(account: "device-private-key")
    }

    private func loadManager() async throws -> NETunnelProviderManager? {
        try await withCheckedThrowingContinuation { (continuation: CheckedContinuation<NETunnelProviderManager?, Error>) in
            NETunnelProviderManager.loadAllFromPreferences { managers, error in
                if let error { continuation.resume(throwing: error); return }
                continuation.resume(returning: managers?.first(where: { $0.localizedDescription == "N-VPN" }))
            }
        }
    }

    private func save(_ manager: NETunnelProviderManager) async throws {
        try await withCheckedThrowingContinuation { (continuation: CheckedContinuation<Void, Error>) in
            manager.saveToPreferences { error in
                if let error { continuation.resume(throwing: error) }
                else { continuation.resume(returning: ()) }
            }
        }
    }

    private func reload(_ manager: NETunnelProviderManager) async throws {
        try await withCheckedThrowingContinuation { (continuation: CheckedContinuation<Void, Error>) in
            manager.loadFromPreferences { error in
                if let error { continuation.resume(throwing: error) }
                else { continuation.resume(returning: ()) }
            }
        }
    }

    private func observeStatus() {
        if let observer { NotificationCenter.default.removeObserver(observer) }
        guard let connection = manager?.connection else { return }
        observer = NotificationCenter.default.addObserver(
            forName: .NEVPNStatusDidChange,
            object: connection,
            queue: .main
        ) { [weak self] _ in
            Task { @MainActor in
                guard let self, let connection = self.manager?.connection else { return }
                self.isConnected = connection.status == .connected
                self.statusText = self.isConnected ? "WireGuard tunnel active" : String(describing: connection.status)
                self.onStatusChange?(self.isConnected, self.statusText)
            }
        }
    }
}

private enum TunnelControllerError: LocalizedError {
    case emptyProfile
    case invalidPeerCount
    var errorDescription: String? {
        switch self {
        case .emptyProfile: "Import an enrollment profile before connecting."
        case .invalidPeerCount: "N-VPN requires exactly one authenticated Entry peer."
        }
    }
}
