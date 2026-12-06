import SwiftUI
import WireGuardKit

private struct EnrollmentProfile: Decodable {
    let clientPublicKey: String
    let clientAddress: String
    let clientIPv6Address: String
    let dns: String
    let endpoint: String
    let serverPublicKey: String
    let presharedKey: String
    let allowedIPs: [String]
    let mtu: UInt16
    let location: String?
}

@MainActor
final class NVPNModel: ObservableObject {
    @Published var publicKey = ""
    @Published var fingerprint = ""
    @Published var profileJSON = ""
    @Published var location = "No location configured"
    @Published var status = "Not connected"
    @Published var connected = false
    @Published var error: String?

    private var privateKey: PrivateKey?
    let tunnel = TunnelController()

    init() {
        if let value = try? SecureTunnelStore.load(account: "device-private-key"),
           let key = PrivateKey(base64Key: value) {
            privateKey = key
            publicKey = key.publicKey.base64Key
            fingerprint = Self.fingerprint(publicKey)
        }
        tunnel.onStatusChange = { [weak self] connected, status in
            self?.connected = connected
            self?.status = status
        }
        if let savedLocation = try? SecureTunnelStore.load(account: "wg-location") {
            location = savedLocation
        }
        Task { await tunnel.refresh() }
    }

    func generateKey() {
        let key = PrivateKey()
        privateKey = key
        publicKey = key.publicKey.base64Key
        fingerprint = Self.fingerprint(publicKey)
        do {
            try SecureTunnelStore.save(key.base64Key, account: "device-private-key")
            error = nil
            status = "Device key generated. Share only the public key with the operator."
        } catch {
            self.error = error.localizedDescription
        }
    }

    func importProfile() {
        guard let privateKey else {
            error = "Generate a device key before importing the enrollment profile."
            return
        }
        do {
            let profile = try JSONDecoder().decode(EnrollmentProfile.self, from: Data(profileJSON.utf8))
            guard profile.clientPublicKey == privateKey.publicKey.base64Key else {
                throw NVPNError.profileKeyMismatch
            }
            guard profile.clientAddress.hasPrefix("10.64.") && profile.clientAddress.hasSuffix("/32"),
                  profile.clientIPv6Address.hasPrefix("fd64:64::") && profile.clientIPv6Address.hasSuffix("/128"),
                  profile.dns == "10.64.0.1",
                  profile.allowedIPs == ["0.0.0.0/0", "::/0"],
                  (1280...1420).contains(profile.mtu),
                  validEndpoint(profile.endpoint) else {
                throw NVPNError.invalidProfile
            }
            let config = """
            [Interface]
            PrivateKey = \(privateKey.base64Key)
            Address = \(profile.clientAddress), \(profile.clientIPv6Address)
            DNS = \(profile.dns)
            MTU = \(profile.mtu)

            [Peer]
            PublicKey = \(profile.serverPublicKey)
            PresharedKey = \(profile.presharedKey)
            AllowedIPs = 0.0.0.0/0, ::/0
            Endpoint = \(profile.endpoint)
            PersistentKeepalive = 25
            """
            _ = try TunnelConfiguration(fromWgQuickConfig: config, called: "N-VPN")
            location = profile.location ?? "Assigned VPN gateway"
            try SecureTunnelStore.save(location, account: "wg-location")
            profileJSON = ""
            error = nil
            status = "Enrollment profile validated. Import saved securely to Keychain on connect."
            Task {
                do { try await tunnel.connect(wgQuickConfig: config); connected = tunnel.isConnected }
                catch { self.error = error.localizedDescription }
            }
        } catch {
            self.error = error.localizedDescription
        }
    }

    func connect() {
        Task {
            do {
                let profile = try SecureTunnelStore.load(account: "wg-profile")
                guard let profile else { throw NVPNError.noProfile }
                try await tunnel.connect(wgQuickConfig: profile)
                connected = tunnel.isConnected
                status = tunnel.statusText
                error = nil
            } catch { error = error.localizedDescription }
        }
    }

    func disconnect() {
        tunnel.disconnect()
        connected = false
        status = "Disconnecting…"
    }

    private static func fingerprint(_ value: String) -> String {
        let prefix = String(value.prefix(18))
        return "WireGuard public key · \(prefix)…"
    }

    private func validEndpoint(_ value: String) -> Bool {
        guard value.count < 260, !value.contains(where: { $0.isWhitespace || $0.isNewline }) else { return false }
        guard let colon = value.lastIndex(of: ":") else { return false }
        let port = value[value.index(after: colon)...]
        return UInt16(port).map { $0 > 0 } ?? false
    }
}

private enum NVPNError: LocalizedError {
    case profileKeyMismatch
    case invalidProfile
    case noProfile
    var errorDescription: String? {
        switch self {
        case .profileKeyMismatch: "This enrollment profile belongs to a different device key."
        case .invalidProfile: "The profile does not match the N-VPN IPv4/IPv6 full-tunnel requirements."
        case .noProfile: "Import a valid N-VPN enrollment profile first."
        }
    }
}

struct ContentView: View {
    @StateObject private var model = NVPNModel()

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(spacing: 18) {
                    HStack {
                        Image(systemName: "shield.lefthalf.filled")
                            .font(.title2)
                            .foregroundStyle(.green)
                        Text("N-VPN").font(.title2.bold())
                        Spacer()
                        Text(model.connected ? "Connected" : "Not connected")
                            .font(.caption.weight(.semibold))
                            .foregroundStyle(model.connected ? .green : .secondary)
                    }
                    .padding(.top, 12)

                    VStack(alignment: .leading, spacing: 8) {
                        Label("VPN location", systemImage: "mappin.and.ellipse").font(.caption.weight(.semibold)).foregroundStyle(.secondary)
                        Text(model.location).font(.headline)
                    }
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .padding()
                    .background(.quaternary.opacity(0.35), in: RoundedRectangle(cornerRadius: 16))

                    Button {
                        model.connected ? model.disconnect() : model.connect()
                    } label: {
                        Label(model.connected ? "Disconnect" : "Connect", systemImage: "power")
                            .font(.headline)
                            .frame(maxWidth: .infinity)
                            .padding(.vertical, 17)
                    }
                    .buttonStyle(.borderedProminent)
                    .tint(model.connected ? .gray : .green)

                    VStack(alignment: .leading, spacing: 10) {
                        Text("Device identity").font(.headline)
                        Text(model.fingerprint.isEmpty ? "No device key generated" : model.fingerprint)
                            .font(.caption).foregroundStyle(.secondary)
                        Text(model.publicKey.isEmpty ? "Generate a device key to enroll this device." : model.publicKey)
                            .font(.system(.caption2, design: .monospaced))
                            .textSelection(.enabled)
                        Button("Generate device key") { model.generateKey() }
                            .buttonStyle(.bordered)
                            .disabled(!model.publicKey.isEmpty)
                    }
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .padding()
                    .background(.quaternary.opacity(0.35), in: RoundedRectangle(cornerRadius: 16))

                    VStack(alignment: .leading, spacing: 10) {
                        Text("Import enrollment profile").font(.headline)
                        Text("Paste the JSON issued by the N-VPN operator. The profile must match the public key generated on this device.")
                            .font(.caption).foregroundStyle(.secondary)
                        TextEditor(text: $model.profileJSON)
                            .font(.system(.caption2, design: .monospaced))
                            .frame(minHeight: 150)
                            .overlay(RoundedRectangle(cornerRadius: 10).stroke(.secondary.opacity(0.3)))
                        Button("Validate & import profile") { model.importProfile() }
                            .buttonStyle(.borderedProminent)
                            .disabled(model.profileJSON.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty || model.publicKey.isEmpty)
                    }
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .padding()
                    .background(.quaternary.opacity(0.35), in: RoundedRectangle(cornerRadius: 16))

                    if let error = model.error {
                        Text(error).font(.caption).foregroundStyle(.red).frame(maxWidth: .infinity, alignment: .leading)
                    }
                    Text(model.status).font(.caption).foregroundStyle(.secondary).frame(maxWidth: .infinity, alignment: .leading)
                }
                .padding()
            }
            .navigationTitle("Tunnel")
            .navigationBarTitleDisplayMode(.inline)
        }
        .task {
            await model.tunnel.refresh()
            model.connected = model.tunnel.isConnected
            model.status = model.tunnel.statusText
        }
    }
}
