// SPDX-License-Identifier: MIT
// Copyright © 2018-2023 WireGuard LLC. All Rights Reserved.
//
// This file is adapted without modification from the official WireGuard Apple
// project: Sources/Shared/Model/TunnelConfiguration+WgQuickConfig.swift.

import Foundation
import WireGuardKit

extension TunnelConfiguration {
    enum ParserState {
        case inInterfaceSection
        case inPeerSection
        case notInASection
    }

    enum ParseError: Error {
        case invalidLine(String.SubSequence)
        case noInterface
        case multipleInterfaces
        case interfaceHasNoPrivateKey
        case interfaceHasInvalidPrivateKey(String)
        case interfaceHasInvalidListenPort(String)
        case interfaceHasInvalidAddress(String)
        case interfaceHasInvalidDNS(String)
        case interfaceHasInvalidMTU(String)
        case interfaceHasUnrecognizedKey(String)
        case peerHasNoPublicKey
        case peerHasInvalidPublicKey(String)
        case peerHasInvalidPreSharedKey(String)
        case peerHasInvalidAllowedIP(String)
        case peerHasInvalidEndpoint(String)
        case peerHasInvalidPersistentKeepAlive(String)
        case peerHasUnrecognizedKey(String)
        case multiplePeersWithSamePublicKey
        case multipleEntriesForKey(String)
    }

    convenience init(fromWgQuickConfig wgQuickConfig: String, called name: String? = nil) throws {
        var interfaceConfiguration: InterfaceConfiguration?
        var peerConfigurations = [PeerConfiguration]()
        let lines = wgQuickConfig.split { $0.isNewline }
        var parserState = ParserState.notInASection
        var attributes = [String: String]()

        for (lineIndex, line) in lines.enumerated() {
            let trimmedLine = String(line.split(separator: "#", maxSplits: 1, omittingEmptySubsequences: false).first ?? "")
                .trimmingCharacters(in: .whitespacesAndNewlines)
            let lowercasedLine = trimmedLine.lowercased()

            if !trimmedLine.isEmpty {
                if let equalsIndex = trimmedLine.firstIndex(of: "=") {
                    let keyWithCase = trimmedLine[..<equalsIndex].trimmingCharacters(in: .whitespacesAndNewlines)
                    let key = keyWithCase.lowercased()
                    let value = trimmedLine[trimmedLine.index(after: equalsIndex)...].trimmingCharacters(in: .whitespacesAndNewlines)
                    let multipleAllowed: Set<String> = ["address", "allowedips", "dns"]
                    if let present = attributes[key] {
                        guard multipleAllowed.contains(key) else { throw ParseError.multipleEntriesForKey(keyWithCase) }
                        attributes[key] = present + "," + value
                    } else {
                        attributes[key] = value
                    }
                    let interfaceKeys: Set<String> = ["privatekey", "listenport", "address", "dns", "mtu"]
                    let peerKeys: Set<String> = ["publickey", "presharedkey", "allowedips", "endpoint", "persistentkeepalive"]
                    if parserState == .inInterfaceSection, !interfaceKeys.contains(key) {
                        throw ParseError.interfaceHasUnrecognizedKey(keyWithCase)
                    }
                    if parserState == .inPeerSection, !peerKeys.contains(key) {
                        throw ParseError.peerHasUnrecognizedKey(keyWithCase)
                    }
                } else if lowercasedLine != "[interface]" && lowercasedLine != "[peer]" {
                    throw ParseError.invalidLine(line)
                }
            }

            let isLastLine = lineIndex == lines.count - 1
            if isLastLine || lowercasedLine == "[interface]" || lowercasedLine == "[peer]" {
                if parserState == .inInterfaceSection {
                    let interface = try Self.collate(interfaceAttributes: attributes)
                    guard interfaceConfiguration == nil else { throw ParseError.multipleInterfaces }
                    interfaceConfiguration = interface
                } else if parserState == .inPeerSection {
                    peerConfigurations.append(try Self.collate(peerAttributes: attributes))
                }
            }
            if lowercasedLine == "[interface]" {
                parserState = .inInterfaceSection
                attributes.removeAll()
            } else if lowercasedLine == "[peer]" {
                parserState = .inPeerSection
                attributes.removeAll()
            }
        }

        let peerKeys = peerConfigurations.map { $0.publicKey }
        guard peerKeys.count == Set(peerKeys).count else { throw ParseError.multiplePeersWithSamePublicKey }
        guard let interfaceConfiguration else { throw ParseError.noInterface }
        self.init(name: name, interface: interfaceConfiguration, peers: peerConfigurations)
    }

    private static func collate(interfaceAttributes attributes: [String: String]) throws -> InterfaceConfiguration {
        guard let privateKeyString = attributes["privatekey"] else { throw ParseError.interfaceHasNoPrivateKey }
        guard let privateKey = PrivateKey(base64Key: privateKeyString) else { throw ParseError.interfaceHasInvalidPrivateKey(privateKeyString) }
        var interface = InterfaceConfiguration(privateKey: privateKey)
        if let listenPortString = attributes["listenport"] {
            guard let value = UInt16(listenPortString) else { throw ParseError.interfaceHasInvalidListenPort(listenPortString) }
            interface.listenPort = value
        }
        if let addressesString = attributes["address"] {
            var values = [IPAddressRange]()
            for value in addressesString.splitToArray(trimmingCharacters: .whitespacesAndNewlines) {
                guard let address = IPAddressRange(from: value) else { throw ParseError.interfaceHasInvalidAddress(value) }
                values.append(address)
            }
            interface.addresses = values
        }
        if let dnsString = attributes["dns"] {
            var dnsServers = [DNSServer]()
            var dnsSearch = [String]()
            for value in dnsString.splitToArray(trimmingCharacters: .whitespacesAndNewlines) {
                if let server = DNSServer(from: value) { dnsServers.append(server) } else { dnsSearch.append(value) }
            }
            interface.dns = dnsServers
            interface.dnsSearch = dnsSearch
        }
        if let mtuString = attributes["mtu"] {
            guard let mtu = UInt16(mtuString) else { throw ParseError.interfaceHasInvalidMTU(mtuString) }
            interface.mtu = mtu
        }
        return interface
    }

    private static func collate(peerAttributes attributes: [String: String]) throws -> PeerConfiguration {
        guard let publicKeyString = attributes["publickey"] else { throw ParseError.peerHasNoPublicKey }
        guard let publicKey = PublicKey(base64Key: publicKeyString) else { throw ParseError.peerHasInvalidPublicKey(publicKeyString) }
        var peer = PeerConfiguration(publicKey: publicKey)
        if let value = attributes["presharedkey"] {
            guard let key = PreSharedKey(base64Key: value) else { throw ParseError.peerHasInvalidPreSharedKey(value) }
            peer.preSharedKey = key
        }
        if let allowed = attributes["allowedips"] {
            var values = [IPAddressRange]()
            for value in allowed.splitToArray(trimmingCharacters: .whitespacesAndNewlines) {
                guard let address = IPAddressRange(from: value) else { throw ParseError.peerHasInvalidAllowedIP(value) }
                values.append(address)
            }
            peer.allowedIPs = values
        }
        if let endpointString = attributes["endpoint"] {
            guard let endpoint = Endpoint(from: endpointString) else { throw ParseError.peerHasInvalidEndpoint(endpointString) }
            peer.endpoint = endpoint
        }
        if let keepalive = attributes["persistentkeepalive"] {
            guard let value = UInt16(keepalive) else { throw ParseError.peerHasInvalidPersistentKeepAlive(keepalive) }
            peer.persistentKeepAlive = value
        }
        return peer
    }
}
