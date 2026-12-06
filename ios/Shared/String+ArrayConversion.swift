// SPDX-License-Identifier: MIT
// Copyright © 2018-2023 WireGuard LLC. All Rights Reserved.
//
// This helper is adapted without modification from the official WireGuard Apple
// project: Sources/Shared/Model/String+ArrayConversion.swift.

import Foundation

extension String {
    func splitToArray(separator: Character = ",", trimmingCharacters: CharacterSet? = nil) -> [String] {
        split(separator: separator).map { part in
            if let trimmingCharacters {
                return part.trimmingCharacters(in: trimmingCharacters)
            }
            return String(part)
        }
    }
}

extension Optional where Wrapped == String {
    func splitToArray(separator: Character = ",", trimmingCharacters: CharacterSet? = nil) -> [String] {
        switch self {
        case .none: return []
        case .some(let wrapped):
            return wrapped.splitToArray(separator: separator, trimmingCharacters: trimmingCharacters)
        }
    }
}
