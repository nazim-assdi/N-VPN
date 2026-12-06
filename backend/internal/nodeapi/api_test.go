package nodeapi

import (
	"context"
	"encoding/base64"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strconv"
	"strings"
	"testing"
	"time"
)

func testConfig(t *testing.T) Config {
	t.Helper()
	root := t.TempDir()
	exitKeyBytes := make([]byte,32)
	exitKeyBytes[0]=9
	return Config{
		ListenAddr:"127.0.0.1:0",
		AdminToken:strings.Repeat("t",48),
		InterfaceName:"wg-client",
		ExitInterface:"wg-exit",
		PublicEndpoint:"vpn.example.test:51820",
		ExitPeerPublicKey:base64.StdEncoding.EncodeToString(exitKeyBytes),
		RosenpassUnit:"nvpn-rosenpass@entry-exit.service",
		DNSAddress:"10.64.0.1",
		ClientCIDR:"10.64.0.0/16",
		StatePath:filepath.Join(root,"state","clients.json"),
		PSKDirectory:filepath.Join(root,"psk"),
		MaxClients:100,
	}
}

func TestValidatePublicKey(t *testing.T) {
	zero := base64.StdEncoding.EncodeToString(make([]byte,32))
	if _,err:=ValidatePublicKey(zero); err == nil { t.Fatal("zero key must be rejected") }
	raw := make([]byte,32); raw[0]=7
	valid := base64.StdEncoding.EncodeToString(raw)
	got,err := ValidatePublicKey(valid)
	if err != nil || got != valid { t.Fatalf("valid key rejected: %v",err) }
	if _,err:=ValidatePublicKey("not-a-key"); err == nil { t.Fatal("malformed key must be rejected") }
}

func TestLoopbackBindingRequired(t *testing.T) {
	cfg:=testConfig(t); cfg.ListenAddr="0.0.0.0:8088"
	if _,err:=New(cfg,nil); err == nil { t.Fatal("non-loopback binding must be rejected") }
}

func TestClientIPv6AddressDerivesInsideULAClientPool(t *testing.T) {
	address, err := allocateClientIPv6Address("10.64.0.2")
	if err != nil || address != "fd64:64::2/128" {
		t.Fatalf("unexpected IPv6 client address %q, err=%v", address, err)
	}
	if !validClientIPv6Address(address) || validClientIPv6Address("2001:db8::2/128") {
		t.Fatal("IPv6 client address pool validation failed")
	}
}

func TestAddressAllocationSkipsReservedDNSAndExistingClients(t *testing.T) {
	a,err:=New(testConfig(t),nil); if err!=nil { t.Fatal(err) }
	first,err:=a.allocateAddress(); if err!=nil { t.Fatal(err) }
	if first!="10.64.0.2" { t.Fatalf("unexpected first address: %s",first) }
	a.state.Clients=append(a.state.Clients,Client{Address:first})
	second,err:=a.allocateAddress(); if err!=nil { t.Fatal(err) }
	if second!="10.64.0.3" { t.Fatalf("unexpected second address: %s",second) }
}

func TestHealthAndAuthorization(t *testing.T) {
	a,err:=New(testConfig(t),nil); if err!=nil { t.Fatal(err) }
	server:=httptest.NewServer(a.Handler()); defer server.Close()
	resp,err:=http.Get(server.URL+"/healthz"); if err!=nil { t.Fatal(err) }; defer resp.Body.Close()
	if resp.StatusCode!=http.StatusOK { t.Fatalf("health status=%d",resp.StatusCode) }
	if resp.Header.Get("Cache-Control")=="" { t.Fatal("no-store header missing") }
	req,_:=http.NewRequest(http.MethodGet,server.URL+"/v1/clients",nil)
	resp2,err:=http.DefaultClient.Do(req); if err!=nil { t.Fatal(err) }; defer resp2.Body.Close()
	if resp2.StatusCode!=http.StatusUnauthorized { t.Fatalf("unauthenticated status=%d",resp2.StatusCode) }
}

func TestStateFileCreatedWithRestrictedPermissions(t *testing.T) {
	cfg:=testConfig(t); a,err:=New(cfg,nil); if err!=nil { t.Fatal(err) }
	if err:=a.saveState(); err!=nil { t.Fatal(err) }
	info,err:=os.Stat(cfg.StatePath); if err!=nil { t.Fatal(err) }
	if info.Mode().Perm()!=0600 { t.Fatalf("state permissions=%o, want 600",info.Mode().Perm()) }
}

func TestRosenpassPresharedKeyMustBeInstalled(t *testing.T) {
	peerBytes:=make([]byte,32); peerBytes[0]=3
	peer:=base64.StdEncoding.EncodeToString(peerBytes)
	pskBytes:=make([]byte,32); pskBytes[0]=5
	psk:=base64.StdEncoding.EncodeToString(pskBytes)
	if !hasPeerPresharedKey([]byte(peer+"\t"+psk+"\n"),peer) { t.Fatal("valid peer PSK should be detected") }
	zero:=base64.StdEncoding.EncodeToString(make([]byte,32))
	if hasPeerPresharedKey([]byte(peer+"\t"+zero+"\n"),peer) { t.Fatal("all-zero PSK must fail") }
}

func TestRecentHandshakeMustMatchExitPeer(t *testing.T) {
	peerBytes:=make([]byte,32); peerBytes[0]=4
	peer:=base64.StdEncoding.EncodeToString(peerBytes)
	now:=time.Now().Unix()
	fresh:=[]byte(peer+"\t"+strconv.FormatInt(now,10)+"\n")
	if !hasRecentPeerHandshake(fresh,peer,180*time.Second) { t.Fatal("fresh peer handshake should pass") }
	if hasRecentPeerHandshake([]byte(peer+"\t0\n"),peer,180*time.Second) { t.Fatal("zero handshake timestamp must fail") }
}

func TestCheckReadyRequiresRosenpassPSKAndFreshExitHandshake(t *testing.T) {
	cfg := testConfig(t)
	pskBytes := make([]byte, 32)
	pskBytes[0] = 11
	psk := base64.StdEncoding.EncodeToString(pskBytes)
	now := time.Now().Unix()

	runner := func(_ context.Context, binary string, args ...string) ([]byte, error) {
		if binary == "wg" && len(args) >= 3 && args[2] == "preshared-keys" {
			return []byte(cfg.ExitPeerPublicKey + "\t" + psk + "\n"), nil
		}
		if binary == "wg" && len(args) >= 3 && args[2] == "latest-handshakes" {
			return []byte(cfg.ExitPeerPublicKey + "\t" + strconv.FormatInt(now, 10) + "\n"), nil
		}
		if binary == "ip" {
			if len(args) > 0 && args[0] == "rule" {
				return []byte("100: from 10.64.0.0/16 lookup 100\n"), nil
			}
			if len(args) > 1 && args[0] == "-6" && args[1] == "rule" {
				return []byte("100: from fd64:64::/64 lookup 100\n"), nil
			}
			return []byte("default dev wg-exit scope link\n"), nil
		}
		if binary == "nft" {
			return []byte("table inet nvpn_entry {\n chain forward { type filter hook forward priority -10;\n iifname \"wg-client\" oifname \"wg-exit\" ip saddr 10.64.0.0/16 counter accept\n iifname \"wg-client\" oifname \"wg-exit\" ip6 saddr fd64:64::/64 counter accept\n iifname \"wg-client\" counter drop\n }\n}\n"), nil
		}
		return []byte("configured\n"), nil
	}
	api, err := New(cfg, runner)
	if err != nil { t.Fatal(err) }
	if err := api.checkReady(context.Background()); err != nil {
		t.Fatalf("valid dual-stack two-hop node should be ready: %v", err)
	}

	staleRunner := func(_ context.Context, binary string, args ...string) ([]byte, error) {
		if binary == "wg" && len(args) >= 3 && args[2] == "preshared-keys" {
			return []byte(cfg.ExitPeerPublicKey + "\t" + psk + "\n"), nil
		}
		if binary == "wg" && len(args) >= 3 && args[2] == "latest-handshakes" {
			return []byte(cfg.ExitPeerPublicKey + "\t0\n"), nil
		}
		if binary == "ip" {
			if len(args) > 0 && args[0] == "rule" {
				return []byte("100: from 10.64.0.0/16 lookup 100\n"), nil
			}
			if len(args) > 1 && args[0] == "-6" && args[1] == "rule" {
				return []byte("100: from fd64:64::/64 lookup 100\n"), nil
			}
			return []byte("default dev wg-exit scope link\n"), nil
		}
		if binary == "nft" {
			return []byte("table inet nvpn_entry {\n chain forward { type filter hook forward priority -10;\n iifname \"wg-client\" oifname \"wg-exit\" ip saddr 10.64.0.0/16 counter accept\n iifname \"wg-client\" oifname \"wg-exit\" ip6 saddr fd64:64::/64 counter accept\n iifname \"wg-client\" counter drop\n }\n}\n"), nil
		}
		return []byte("configured\n"), nil
	}
	staleAPI, err := New(cfg, staleRunner)
	if err != nil { t.Fatal(err) }
	if err := staleAPI.checkReady(context.Background()); err == nil {
		t.Fatal("node with no recent Entry-to-Exit handshake must not be ready")
	}
}
func TestRouteReadinessRequiresExitDevice(t *testing.T) {
	if !hasDefaultRoute([]byte("default dev wg-exit scope link\n"), "wg-exit") {
		t.Fatal("expected the Exit default route to pass")
	}
	if hasDefaultRoute([]byte("default via 192.0.2.1 dev eth0\n"), "wg-exit") {
		t.Fatal("a WAN default route must not pass Entry readiness")
	}
	if hasDefaultRoute([]byte(""), "wg-exit") {
		t.Fatal("an empty route table must not pass readiness")
	}
}

func TestFirewallReadinessRequiresDualStackAllowAndDropGuard(t *testing.T) {
	secure := []byte("chain forward { type filter hook forward priority -10;\niifname \"wg-client\" oifname \"wg-exit\" ip saddr 10.64.0.0/16 counter accept\niifname \"wg-client\" oifname \"wg-exit\" ip6 saddr fd64:64::/64 counter accept\niifname \"wg-client\" counter drop\n}")
	if !hasEntryFirewallGuard(secure, "wg-client", "wg-exit") {
		t.Fatal("expected Entry IPv4/IPv6 firewall allow rules and fail-closed drop guard")
	}
	open := []byte("chain forward { type filter hook forward priority -10;\niifname \"wg-client\" oifname \"wg-exit\" ip saddr 10.64.0.0/16 counter accept\niifname \"wg-client\" oifname \"wg-exit\" ip6 saddr fd64:64::/64 counter accept\n}")
	if hasEntryFirewallGuard(open, "wg-client", "wg-exit") {
		t.Fatal("missing client fail-closed drop rule must not pass readiness")
	}
	ipv4Only := []byte("chain forward { type filter hook forward priority -10;\niifname \"wg-client\" oifname \"wg-exit\" ip saddr 10.64.0.0/16 counter accept\niifname \"wg-client\" counter drop\n}")
	if hasEntryFirewallGuard(ipv4Only, "wg-client", "wg-exit") {
		t.Fatal("IPv4-only firewall must not pass dual-stack readiness")
	}
}
func TestRestorePeersRejectsSymlinkedPSKFiles(t *testing.T) {
	cfg := testConfig(t)
	if err := os.MkdirAll(cfg.PSKDirectory, 0700); err != nil { t.Fatal(err) }
	target := filepath.Join(t.TempDir(), "real.psk")
	pskBytes := make([]byte, 32)
	pskBytes[0] = 21
	if err := writeSecretFile(target, base64.StdEncoding.EncodeToString(pskBytes)); err != nil { t.Fatal(err) }
	link := filepath.Join(cfg.PSKDirectory, "linked.psk")
	if err := os.Symlink(target, link); err != nil { t.Fatal(err) }

	called := false
	runner := func(_ context.Context, _ string, _ ...string) ([]byte, error) {
		called = true
		return nil, nil
	}
	a, err := New(cfg, runner)
	if err != nil { t.Fatal(err) }
	clientKeyBytes := make([]byte, 32)
	clientKeyBytes[0] = 17
	a.state.Clients = []Client{{
		PublicKey: base64.StdEncoding.EncodeToString(clientKeyBytes),
		Address: "10.64.0.2",
		PSKPath: link,
	}}
	if err := a.RestorePeers(context.Background()); err == nil {
		t.Fatal("symlinked PSK must be rejected")
	}
	if called {
		t.Fatal("WireGuard must not receive a peer with an unsafe PSK path")
	}
}

func TestRestorePeersValidatesIPv4PoolAndRestoresAProtectedPeer(t *testing.T) {
	cfg := testConfig(t)
	if err := os.MkdirAll(cfg.PSKDirectory, 0700); err != nil { t.Fatal(err) }
	pskBytes := make([]byte, 32)
	pskBytes[0] = 23
	pskPath := filepath.Join(cfg.PSKDirectory, "client.psk")
	if err := writeSecretFile(pskPath, base64.StdEncoding.EncodeToString(pskBytes)); err != nil { t.Fatal(err) }

	clientKeyBytes := make([]byte, 32)
	clientKeyBytes[0] = 19
	clientKey := base64.StdEncoding.EncodeToString(clientKeyBytes)
	calls := 0
	runner := func(_ context.Context, binary string, args ...string) ([]byte, error) {
		if binary == "wg" && len(args) > 0 && args[0] == "set" { calls++ }
		return nil, nil
	}
	a, err := New(cfg, runner)
	if err != nil { t.Fatal(err) }
	a.state.Clients = []Client{{PublicKey:clientKey, Address:"10.64.0.2", PSKPath:pskPath}}
	if err := a.RestorePeers(context.Background()); err != nil {
		t.Fatalf("valid runtime peer should be restored: %v", err)
	}
	if calls != 1 { t.Fatalf("WireGuard restore calls=%d, want 1", calls) }

	a.state.Clients[0].Address = "10.65.0.2"
	if err := a.RestorePeers(context.Background()); err == nil {
		t.Fatal("client address outside configured pool must be rejected")
	}
}
