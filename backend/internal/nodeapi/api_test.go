package nodeapi

import (
	"encoding/base64"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func testConfig(t *testing.T) Config {
	t.Helper()
	root := t.TempDir()
	return Config{
		ListenAddr:"127.0.0.1:0",
		AdminToken:strings.Repeat("t",48),
		InterfaceName:"wg-client",
		ExitInterface:"wg-exit",
		PublicEndpoint:"vpn.example.test:51820",
		DNSAddress:"10.64.0.1",
		ClientCIDR:"10.64.0.0/16",
		StatePath:filepath.Join(root,"state","clients.json"),
		PSKDirectory:filepath.Join(root,"psk"),
		MaxClients:100,
	}
}

func TestValidatePublicKey(t *testing.T) {
	zero := base64.StdEncoding.EncodeToString(make([]byte,32))
	if _,err := ValidatePublicKey(zero); err == nil { t.Fatal("zero key must be rejected") }
	raw := make([]byte,32); raw[0]=7
	valid := base64.StdEncoding.EncodeToString(raw)
	got,err := ValidatePublicKey(valid)
	if err != nil || got != valid { t.Fatalf("valid key rejected: %v",err) }
	if _,err := ValidatePublicKey("not-a-key"); err == nil { t.Fatal("malformed key must be rejected") }
}

func TestLoopbackBindingRequired(t *testing.T) {
	cfg:=testConfig(t); cfg.ListenAddr="0.0.0.0:8088"
	if _,err:=New(cfg,nil); err == nil { t.Fatal("non-loopback binding must be rejected") }
}

func TestAddressAllocationSkipsDNSAndExistingClients(t *testing.T) {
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
	if resp2.StatusCode!=http.StatusUnauthorized { t.Fatalf("unauthenticated request status=%d",resp2.StatusCode) }
}

func TestStateFileCreatedWithRestrictedPermissions(t *testing.T) {
	cfg:=testConfig(t); a,err:=New(cfg,nil); if err!=nil { t.Fatal(err) }
	if err:=a.saveState(); err!=nil { t.Fatal(err) }
	info,err:=os.Stat(cfg.StatePath); if err!=nil { t.Fatal(err) }
	if info.Mode().Perm()!=0600 { t.Fatalf("state permissions=%o, want 600",info.Mode().Perm()) }
}
