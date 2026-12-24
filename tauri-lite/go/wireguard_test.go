package main

import (
	"encoding/json"
	"strings"
	"testing"
)

func TestParseWireGuardProfile(t *testing.T) {
	raw := "# N-VPN-Name: Proton Netherlands\n" +
		"[Interface]\n" +
		"PrivateKey = AQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQE=\n" +
		"Address = 10.2.0.2/32, fd00::2/128\n" +
		"DNS = 10.2.0.1\n\n" +
		"[Peer]\n" +
		"PublicKey = AgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgI=\n" +
		"Endpoint = nl-free.example.net:51820\n" +
		"AllowedIPs = 0.0.0.0/0, ::/0\n" +
		"PersistentKeepalive = 25\n"
	result, err := parseWireGuardProfile(raw)
	if err != nil { t.Fatal(err) }
	var config struct {
		Endpoints []struct {
			Type string `json:"type"`
			Tag string `json:"tag"`
			System bool `json:"system"`
			Address []string `json:"address"`
			PrivateKey string `json:"private_key"`
			Peers []struct {
				Address string `json:"address"`
				Port uint16 `json:"port"`
				PersistentKeepalive int `json:"persistent_keepalive_interval"`
				AllowedIPs []string `json:"allowed_ips"`
			} `json:"peers"`
		} `json:"endpoints"`
	}
	if err := json.Unmarshal([]byte(result), &config); err != nil { t.Fatal(err) }
	if len(config.Endpoints) != 1 { t.Fatalf("got %d endpoints, want 1", len(config.Endpoints)) }
	ep := config.Endpoints[0]
	if ep.Type != "wireguard" || ep.System { t.Fatalf("unexpected endpoint: %+v", ep) }
	if !strings.Contains(ep.Tag, "proton-netherlands") { t.Fatalf("unexpected tag %q", ep.Tag) }
	if len(ep.Address) != 2 || len(ep.Peers) != 1 { t.Fatalf("bad address/peer count: %d/%d", len(ep.Address), len(ep.Peers)) }
	if ep.Peers[0].Address != "nl-free.example.net" || ep.Peers[0].Port != 51820 || ep.Peers[0].PersistentKeepalive != 25 {
		t.Fatalf("bad peer fields: %+v", ep.Peers[0])
	}
}

func TestParseWireGuardProfileRejectsInvalidKeysAndEndpoints(t *testing.T) {
	tests := []string{
		"[Peer]\nPublicKey = key\n",
		"[Interface]\nPrivateKey = nope\nAddress = 10.0.0.2/32\n[Peer]\nPublicKey = AgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgI=\nEndpoint = host:51820\nAllowedIPs = 0.0.0.0/0\n",
		"[Interface]\nPrivateKey = AQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQE=\nAddress = 10.0.0.2/32\n[Peer]\nPublicKey = AgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgI=\nEndpoint = host:bad\nAllowedIPs = 0.0.0.0/0\n",
	}
	for index, raw := range tests {
		if _, err := parseWireGuardProfile(raw); err == nil { t.Fatalf("case %d: expected an error", index) }
	}
}
