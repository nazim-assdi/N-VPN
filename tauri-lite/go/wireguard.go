package main

import (
	"bufio"
	"encoding/base64"
	"encoding/json"
	"fmt"
	"net"
	"net/netip"
	"strconv"
	"strings"
)

func parseWireGuardProfile(raw string) (string, error) {
	interfaceValues := make(map[string]string)
	peerValues := make([]map[string]string, 0, 1)
	section := ""
	nickname := ""
	scanner := bufio.NewScanner(strings.NewReader(raw))
	scanner.Buffer(make([]byte, 4096), 1024*1024)
	for lineNo := 1; scanner.Scan(); lineNo++ {
		line := strings.TrimSpace(scanner.Text())
		if line == "" { continue }
		if strings.HasPrefix(line, "#") || strings.HasPrefix(line, ";") {
			const prefix = "# N-VPN-Name:"
			if strings.HasPrefix(strings.ToLower(line), strings.ToLower(prefix)) { nickname = strings.TrimSpace(line[len(prefix):]) }
			continue
		}
		if strings.HasPrefix(line, "[") && strings.HasSuffix(line, "]") {
			section = strings.ToLower(strings.TrimSpace(line[1:len(line)-1]))
			switch section {
			case "interface":
				if len(interfaceValues) > 0 { return "", fmt.Errorf("WireGuard config contains more than one [Interface] section") }
			case "peer":
				peerValues = append(peerValues, make(map[string]string))
			default:
				return "", fmt.Errorf("unsupported WireGuard section %q on line %d", section, lineNo)
			}
			continue
		}
		key, value, ok := strings.Cut(line, "=")
		if !ok || section == "" { return "", fmt.Errorf("invalid WireGuard directive on line %d", lineNo) }
		key, value = strings.ToLower(strings.TrimSpace(key)), strings.TrimSpace(value)
		destination := interfaceValues
		if section == "peer" {
			if len(peerValues) == 0 { return "", fmt.Errorf("WireGuard peer missing on line %d", lineNo) }
			destination = peerValues[len(peerValues)-1]
		}
		if _, exists := destination[key]; exists { return "", fmt.Errorf("duplicate WireGuard setting %q on line %d", key, lineNo) }
		destination[key] = value
	}
	if err := scanner.Err(); err != nil { return "", fmt.Errorf("read WireGuard config: %w", err) }
	if len(interfaceValues) == 0 { return "", fmt.Errorf("WireGuard config is missing [Interface]") }
	privateKey := interfaceValues["privatekey"]
	if err := validateWireGuardKey("PrivateKey", privateKey); err != nil { return "", err }
	addresses := splitWireGuardValues(interfaceValues["address"])
	if len(addresses) == 0 { return "", fmt.Errorf("WireGuard config is missing Interface Address") }
	for _, address := range addresses {
		if _, err := netip.ParsePrefix(address); err != nil { return "", fmt.Errorf("invalid WireGuard interface address %q: %w", address, err) }
	}
	mtu := 0
	if rawMTU := interfaceValues["mtu"]; rawMTU != "" {
		value, err := strconv.Atoi(rawMTU)
		if err != nil || value < 576 || value > 9000 { return "", fmt.Errorf("invalid WireGuard MTU %q", rawMTU) }
		mtu = value
	}
	if len(peerValues) == 0 { return "", fmt.Errorf("WireGuard config is missing [Peer]") }
	peers := make([]map[string]any, 0, len(peerValues))
	firstHost := ""
	for index, values := range peerValues {
		publicKey := values["publickey"]
		if err := validateWireGuardKey(fmt.Sprintf("Peer %d PublicKey", index+1), publicKey); err != nil { return "", err }
		host, portText, err := net.SplitHostPort(values["endpoint"])
		if err != nil || strings.TrimSpace(host) == "" { return "", fmt.Errorf("invalid WireGuard Peer %d Endpoint %q", index+1, values["endpoint"]) }
		port, err := strconv.Atoi(portText)
		if err != nil || port < 1 || port > 65535 { return "", fmt.Errorf("invalid WireGuard Peer %d endpoint port %q", index+1, portText) }
		allowedIPs := splitWireGuardValues(values["allowedips"])
		if len(allowedIPs) == 0 { return "", fmt.Errorf("WireGuard Peer %d is missing AllowedIPs", index+1) }
		for _, prefix := range allowedIPs {
			if _, err := netip.ParsePrefix(prefix); err != nil { return "", fmt.Errorf("invalid WireGuard Peer %d AllowedIP %q: %w", index+1, prefix, err) }
		}
		peer := map[string]any{"address":host,"port":uint16(port),"public_key":publicKey,"allowed_ips":allowedIPs}
		if psk := values["presharedkey"]; psk != "" {
			if err := validateWireGuardKey(fmt.Sprintf("Peer %d PresharedKey", index+1), psk); err != nil { return "", err }
			peer["pre_shared_key"] = psk
		}
		if rawKeepalive := values["persistentkeepalive"]; rawKeepalive != "" {
			keepalive, err := strconv.Atoi(rawKeepalive)
			if err != nil || keepalive < 0 || keepalive > 65535 { return "", fmt.Errorf("invalid WireGuard Peer %d PersistentKeepalive %q", index+1, rawKeepalive) }
			peer["persistent_keepalive_interval"] = keepalive
		}
		peers = append(peers, peer)
		if firstHost == "" { firstHost = strings.ToLower(host) }
	}
	name := nickname
	if name == "" { name = firstHost }
	tag := "nvpn-wg-" + wireGuardSlug(name) + "-" + wireGuardSlug(firstHost)
	if len(tag) > 63 { tag = strings.TrimRight(tag[:63], "-") }
	endpoint := map[string]any{"type":"wireguard","tag":tag,"system":false,"address":addresses,"private_key":privateKey,"peers":peers}
	if mtu > 0 { endpoint["mtu"] = mtu }
	config, err := json.Marshal(map[string]any{"endpoints":[]any{endpoint}})
	if err != nil { return "", fmt.Errorf("encode WireGuard endpoint: %w", err) }
	return string(config), nil
}

func splitWireGuardValues(raw string) []string {
	seen := make(map[string]struct{})
	values := make([]string, 0)
	for _, part := range strings.Split(raw, ",") {
		part = strings.TrimSpace(part)
		if part == "" { continue }
		if _, ok := seen[part]; ok { continue }
		seen[part] = struct{}{}
		values = append(values, part)
	}
	return values
}

func validateWireGuardKey(label, value string) error {
	decoded, err := base64.StdEncoding.DecodeString(value)
	if err != nil || len(decoded) != 32 { return fmt.Errorf("invalid or missing WireGuard %s", label) }
	return nil
}

func wireGuardSlug(value string) string {
	var result strings.Builder
	lastDash := false
	for _, r := range strings.ToLower(value) {
		if (r >= 'a' && r <= 'z') || (r >= '0' && r <= '9') { result.WriteRune(r); lastDash = false
		} else if result.Len() > 0 && !lastDash { result.WriteByte('-'); lastDash = true }
	}
	return strings.Trim(result.String(), "-")
}
