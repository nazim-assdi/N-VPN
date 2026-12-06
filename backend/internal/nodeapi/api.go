package nodeapi

import (
	"context"
	"crypto/rand"
	"crypto/sha256"
	"crypto/subtle"
	"encoding/base64"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net"
	"net/http"
	"os"
	"os/exec"
	"path/filepath"
	"regexp"
	"sort"
	"strings"
	"sync"
	"time"
)

type Config struct {
	ListenAddr string
	AdminToken string
	InterfaceName string
	ExitInterface string
	PublicEndpoint string
	ExitPeerPublicKey string
	RosenpassUnit string
	DNSAddress string
	ClientCIDR string
	StatePath string
	PSKDirectory string
	MaxClients int
}

type Client struct {
	PublicKey string \`json:"publicKey"\`
	Address string \`json:"address"\`
	Name string \`json:"name"\`
	CreatedAt time.Time \`json:"createdAt"\`
	PSKPath string \`json:"-"\`
}

type state struct {
	Clients []Client \`json:"clients"\`
}

type CreateClientRequest struct {
	PublicKey string \`json:"publicKey"\`
	Name string \`json:"name,omitempty"\`
}

type ClientProfile struct {
	ClientPublicKey string \`json:"clientPublicKey"\`
	ClientAddress string \`json:"clientAddress"\`
	DNS string \`json:"dns"\`
	Endpoint string \`json:"endpoint"\`
	ServerPublicKey string \`json:"serverPublicKey"\`
	PresharedKey string \`json:"presharedKey"\`
	AllowedIPs []string \`json:"allowedIPs"\`
	MTU int \`json:"mtu"\`
	Mode string \`json:"mode"\`
}

type CommandRunner func(context.Context, string, ...string) ([]byte, error)

type API struct {
	cfg Config
	run CommandRunner
	mu sync.Mutex
	state state
}

var (
	ifacePattern = regexp.MustCompile(\`^[a-zA-Z0-9_.-]{1,15}$\`)
	namePattern = regexp.MustCompile(\`^[a-zA-Z0-9 _.-]{0,48}$\`)
)

func New(cfg Config, runner CommandRunner) (*API, error) {
	if runner == nil { runner = runCommand }
	if err := validateConfig(cfg); err != nil { return nil, err }
	a := &API{cfg: cfg, run: runner}
	if err := a.loadState(); err != nil { return nil, fmt.Errorf("load node state: %w", err) }
	return a, nil
}

func validateConfig(cfg Config) error {
	host, _, err := net.SplitHostPort(cfg.ListenAddr)
	if err != nil { return fmt.Errorf("NVPN_LISTEN_ADDR must be host:port: %w", err) }
	ip := net.ParseIP(host)
	if ip == nil || !ip.IsLoopback() { return errors.New("node API must bind to a loopback address; expose it only through a trusted management channel") }
	if len(cfg.AdminToken) < 32 { return errors.New("NVPN_ADMIN_TOKEN must contain at least 32 characters") }
	if !ifacePattern.MatchString(cfg.InterfaceName) || !ifacePattern.MatchString(cfg.ExitInterface) { return errors.New("invalid WireGuard interface name") }
	if _, _, err := net.SplitHostPort(cfg.PublicEndpoint); err != nil { return fmt.Errorf("NVPN_PUBLIC_ENDPOINT must be host:port: %w", err) }
	if _, err := ValidatePublicKey(cfg.ExitPeerPublicKey); err != nil { return errors.New("NVPN_EXIT_PEER_PUBLIC_KEY must be a valid WireGuard public key") }
	if !regexp.MustCompile(`^[a-zA-Z0-9_.@-]{1,100}package nodeapi

import (
	"context"
	"crypto/rand"
	"crypto/sha256"
	"crypto/subtle"
	"encoding/base64"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net"
	"net/http"
	"os"
	"os/exec"
	"path/filepath"
	"regexp"
	"sort"
	"strings"
	"sync"
	"time"
)

type Config struct {
	ListenAddr string
	AdminToken string
	InterfaceName string
	ExitInterface string
	PublicEndpoint string
	ExitPeerPublicKey string
	RosenpassUnit string
	DNSAddress string
	ClientCIDR string
	StatePath string
	PSKDirectory string
	MaxClients int
}

type Client struct {
	PublicKey string \`json:"publicKey"\`
	Address string \`json:"address"\`
	Name string \`json:"name"\`
	CreatedAt time.Time \`json:"createdAt"\`
	PSKPath string \`json:"-"\`
}

type state struct {
	Clients []Client \`json:"clients"\`
}

type CreateClientRequest struct {
	PublicKey string \`json:"publicKey"\`
	Name string \`json:"name,omitempty"\`
}

type ClientProfile struct {
	ClientPublicKey string \`json:"clientPublicKey"\`
	ClientAddress string \`json:"clientAddress"\`
	DNS string \`json:"dns"\`
	Endpoint string \`json:"endpoint"\`
	ServerPublicKey string \`json:"serverPublicKey"\`
	PresharedKey string \`json:"presharedKey"\`
	AllowedIPs []string \`json:"allowedIPs"\`
	MTU int \`json:"mtu"\`
	Mode string \`json:"mode"\`
}

type CommandRunner func(context.Context, string, ...string) ([]byte, error)

type API struct {
	cfg Config
	run CommandRunner
	mu sync.Mutex
	state state
}

var (
	ifacePattern = regexp.MustCompile(\`^[a-zA-Z0-9_.-]{1,15}$\`)
	namePattern = regexp.MustCompile(\`^[a-zA-Z0-9 _.-]{0,48}$\`)
)

func New(cfg Config, runner CommandRunner) (*API, error) {
	if runner == nil { runner = runCommand }
	if err := validateConfig(cfg); err != nil { return nil, err }
	a := &API{cfg: cfg, run: runner}
	if err := a.loadState(); err != nil { return nil, fmt.Errorf("load node state: %w", err) }
	return a, nil
}

func validateConfig(cfg Config) error {
	host, _, err := net.SplitHostPort(cfg.ListenAddr)
	if err != nil { return fmt.Errorf("NVPN_LISTEN_ADDR must be host:port: %w", err) }
	ip := net.ParseIP(host)
	if ip == nil || !ip.IsLoopback() { return errors.New("node API must bind to a loopback address; expose it only through a trusted management channel") }
	if len(cfg.AdminToken) < 32 { return errors.New("NVPN_ADMIN_TOKEN must contain at least 32 characters") }
	if !ifacePattern.MatchString(cfg.InterfaceName) || !ifacePattern.MatchString(cfg.ExitInterface) { return errors.New("invalid WireGuard interface name") }
	).MatchString(cfg.RosenpassUnit) { return errors.New("NVPN_ROSENPASS_UNIT contains unsupported characters") }
	if net.ParseIP(cfg.DNSAddress) == nil { return errors.New("NVPN_DNS_ADDRESS must be an IP address") }
	_, network, err := net.ParseCIDR(cfg.ClientCIDR)
	if err != nil || network.IP.To4() == nil { return errors.New("NVPN_CLIENT_CIDR must be a valid IPv4 CIDR") }
	if cfg.StatePath == "" || cfg.PSKDirectory == "" { return errors.New("state and PSK runtime paths are required") }
	if cfg.MaxClients < 1 || cfg.MaxClients > 60000 { return errors.New("NVPN_MAX_CLIENTS must be between 1 and 60000") }
	return nil
}

func runCommand(ctx context.Context, name string, args ...string) ([]byte, error) {
	cmd := exec.CommandContext(ctx, name, args...)
	return cmd.Output()
}

func (a *API) Handler() http.Handler {
	mux := http.NewServeMux()
	mux.HandleFunc("GET /healthz", a.health)
	mux.HandleFunc("GET /readyz", a.ready)
	mux.Handle("POST /v1/clients", a.authorize(http.HandlerFunc(a.createClient)))
	mux.Handle("DELETE /v1/clients", a.authorize(http.HandlerFunc(a.deleteClient)))
	mux.Handle("GET /v1/clients", a.authorize(http.HandlerFunc(a.listClients)))
	return securityHeaders(mux)
}

func securityHeaders(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("X-Content-Type-Options", "nosniff")
		w.Header().Set("Cache-Control", "no-store, max-age=0")
		w.Header().Set("Pragma", "no-cache")
		w.Header().Set("Referrer-Policy", "no-referrer")
		w.Header().Set("X-Frame-Options", "DENY")
		w.Header().Set("Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'")
		next.ServeHTTP(w, r)
	})
}

func (a *API) authorize(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		const prefix = "Bearer "
		header := r.Header.Get("Authorization")
		if !strings.HasPrefix(header, prefix) { writeError(w, http.StatusUnauthorized, "unauthorized"); return }
		provided := strings.TrimSpace(strings.TrimPrefix(header, prefix))
		if len(provided) != len(a.cfg.AdminToken) || subtle.ConstantTimeCompare([]byte(provided), []byte(a.cfg.AdminToken)) != 1 {
			writeError(w, http.StatusUnauthorized, "unauthorized")
			return
		}
		next.ServeHTTP(w, r)
	})
}

func (a *API) health(w http.ResponseWriter, _ *http.Request) {
	writeJSON(w, http.StatusOK, map[string]string{"status":"ok", "service":"nvpn-node-api"})
}

func (a *API) ready(w http.ResponseWriter, r *http.Request) {
	if err := a.checkReady(r.Context()); err != nil {
		writeJSON(w, http.StatusServiceUnavailable, map[string]string{"status":"not_ready", "reason":"required two-hop tunnel, route or firewall is missing"})
		return
	}
	writeJSON(w, http.StatusOK, map[string]string{"status":"ready", "mode":"two-hop-required"})
}

func (a *API) checkReady(ctx context.Context) error {
	checks := []struct{ binary string; args []string }{
		{"wg", []string{"show", a.cfg.InterfaceName}},
		{"wg", []string{"show", a.cfg.ExitInterface}},
		{"wg", []string{"show", a.cfg.ExitInterface, "preshared-keys"}},
		{"wg", []string{"show", a.cfg.ExitInterface, "latest-handshakes"}},
		{"systemctl", []string{"is-active", "--quiet", a.cfg.RosenpassUnit}},
		{"ip", []string{"route", "show", "table", "100", "default", "dev", a.cfg.ExitInterface}},
		{"nft", []string{"list", "table", "inet", "nvpn_entry"}},
	}
	for index, item := range checks {
		checkCtx, cancel := context.WithTimeout(ctx, 3*time.Second)
		out, err := a.run(checkCtx, item.binary, item.args...)
		cancel()
		if err != nil { return fmt.Errorf("%s readiness check failed", item.binary) }
		if index == 2 {
			if !hasPeerPresharedKey(out, a.cfg.ExitPeerPublicKey) { clear(out); return errors.New("Rosenpass PSK is not installed for the Exit peer") }
			clear(out)
		}
		if index == 3 {
			if !hasRecentPeerHandshake(out, a.cfg.ExitPeerPublicKey, 180*time.Second) { clear(out); return errors.New("Entry-to-Exit WireGuard handshake is missing or stale") }
			clear(out)
		}
	}
	return nil
}

func hasPeerPresharedKey(output []byte, peerPublicKey string) bool {
	defer clear(output)
	for _, line := range strings.Split(string(output), "\n") {
		fields := strings.Fields(line)
		if len(fields) < 2 || fields[0] != peerPublicKey { continue }
		key, err := ValidatePublicKey(fields[1])
		return err == nil && key != ""
	}
	return false
}

func hasRecentPeerHandshake(output []byte, peerPublicKey string, maxAge time.Duration) bool {
	defer clear(output)
	now := time.Now()
	for _, line := range strings.Split(string(output), "\\n") {
		fields := strings.Fields(line)
		if len(fields) < 2 || fields[0] != peerPublicKey { continue }
		var stamp int64
		if _, err := fmt.Sscan(fields[1], &stamp); err != nil || stamp <= 0 { return false }
		age := now.Sub(time.Unix(stamp, 0))
		return age >= 0 && age <= maxAge
	}
	return false
}

func (a *API) createClient(w http.ResponseWriter, r *http.Request) {
	r.Body = http.MaxBytesReader(w, r.Body, 8*1024)
	defer r.Body.Close()
	decoder := json.NewDecoder(r.Body)
	decoder.DisallowUnknownFields()
	var req CreateClientRequest
	if err := decoder.Decode(&req); err != nil { writeError(w, http.StatusBadRequest, "invalid JSON request"); return }
	if err := ensureEOF(decoder); err != nil { writeError(w, http.StatusBadRequest, "unexpected trailing JSON"); return }
	publicKey, err := ValidatePublicKey(req.PublicKey)
	if err != nil { writeError(w, http.StatusBadRequest, "invalid WireGuard public key"); return }
	req.Name = strings.TrimSpace(req.Name)
	if !namePattern.MatchString(req.Name) { writeError(w, http.StatusBadRequest, "client name contains unsupported characters"); return }

	a.mu.Lock()
	defer a.mu.Unlock()
	if len(a.state.Clients) >= a.cfg.MaxClients { writeError(w, http.StatusConflict, "client capacity reached"); return }
	for _, client := range a.state.Clients {
		if client.PublicKey == publicKey { writeError(w, http.StatusConflict, "client is already enrolled"); return }
	}
	if err := a.checkReady(r.Context()); err != nil {
		writeError(w, http.StatusServiceUnavailable, "two-hop node is not ready; no client was enrolled")
		return
	}
	serverKeyBytes, err := a.run(r.Context(), "wg", "show", a.cfg.InterfaceName, "public-key")
	if err != nil { writeError(w, http.StatusServiceUnavailable, "unable to read server public key"); return }
	serverPublicKey, err := ValidatePublicKey(strings.TrimSpace(string(serverKeyBytes)))
	if err != nil { writeError(w, http.StatusServiceUnavailable, "server public key is invalid"); return }

	address, err := a.allocateAddress()
	if err != nil { writeError(w, http.StatusConflict, "no free client addresses"); return }
	psk := make([]byte, 32)
	if _, err := rand.Read(psk); err != nil { writeError(w, http.StatusInternalServerError, "secure random generation failed"); return }
	pskText := base64.StdEncoding.EncodeToString(psk)
	defer clear(psk)

	if err := os.MkdirAll(a.cfg.PSKDirectory, 0700); err != nil { writeError(w, http.StatusInternalServerError, "unable to prepare runtime key storage"); return }
	hash := sha256.Sum256([]byte(publicKey))
	pskPath := filepath.Join(a.cfg.PSKDirectory, hex.EncodeToString(hash[:])+".psk")
	if err := writeSecretFile(pskPath, pskText); err != nil { writeError(w, http.StatusInternalServerError, "unable to store peer key material"); return }

	if _, err := a.run(r.Context(), "wg", "set", a.cfg.InterfaceName, "peer", publicKey, "preshared-key", pskPath, "allowed-ips", address+"/32"); err != nil {
		_ = os.Remove(pskPath)
		writeError(w, http.StatusServiceUnavailable, "WireGuard rejected the peer configuration")
		return
	}

	client := Client{PublicKey:publicKey, Address:address, Name:req.Name, CreatedAt:time.Now().UTC(), PSKPath:pskPath}
	a.state.Clients = append(a.state.Clients, client)
	if err := a.saveState(); err != nil {
		_, _ = a.run(r.Context(), "wg", "set", a.cfg.InterfaceName, "peer", publicKey, "remove")
		_ = os.Remove(pskPath)
		a.state.Clients = a.state.Clients[:len(a.state.Clients)-1]
		writeError(w, http.StatusInternalServerError, "could not persist runtime peer state")
		return
	}

	profile := ClientProfile{
		ClientPublicKey:publicKey,
		ClientAddress:address+"/32",
		DNS:a.cfg.DNSAddress,
		Endpoint:a.cfg.PublicEndpoint,
		ServerPublicKey:serverPublicKey,
		PresharedKey:pskText,
		AllowedIPs:[]string{"0.0.0.0/0","::/0"},
		MTU:1380,
		Mode:"wireguard-client-to-entry; rosenpass-pq-on-entry-to-exit",
	}
	writeJSON(w, http.StatusCreated, profile)
}

func (a *API) deleteClient(w http.ResponseWriter, r *http.Request) {
	publicKey, err := ValidatePublicKey(r.URL.Query().Get("publicKey"))
	if err != nil { writeError(w, http.StatusBadRequest, "valid publicKey query parameter is required"); return }
	a.mu.Lock()
	defer a.mu.Unlock()
	index := -1
	for i, client := range a.state.Clients { if client.PublicKey == publicKey { index = i; break } }
	if index < 0 { writeError(w, http.StatusNotFound, "client not found"); return }
	client := a.state.Clients[index]
	if _, err := a.run(r.Context(), "wg", "set", a.cfg.InterfaceName, "peer", publicKey, "remove"); err != nil {
		writeError(w, http.StatusServiceUnavailable, "WireGuard peer removal failed"); return
	}
	a.state.Clients = append(a.state.Clients[:index], a.state.Clients[index+1:]...)
	if err := a.saveState(); err != nil {
		writeError(w, http.StatusInternalServerError, "peer removed from tunnel but runtime state update failed"); return
	}
	if client.PSKPath != "" { _ = os.Remove(client.PSKPath) }
	w.WriteHeader(http.StatusNoContent)
}

func (a *API) RestorePeers(ctx context.Context) error {
	a.mu.Lock()
	defer a.mu.Unlock()
	for _, client := range a.state.Clients {
		if _, err := ValidatePublicKey(client.PublicKey); err != nil { return errors.New("runtime peer state contains an invalid public key") }
		rel, err := filepath.Rel(a.cfg.PSKDirectory, client.PSKPath)
		if err != nil || rel == "." || strings.HasPrefix(rel, "..") { return errors.New("runtime peer state contains an unsafe PSK path") }
		if client.PSKPath == "" { return errors.New("runtime peer state is missing a PSK path") }
		if _, err := os.Stat(client.PSKPath); err != nil { return fmt.Errorf("peer PSK is unavailable; re-enrollment required: %w", err) }
		if _, err := a.run(ctx, "wg", "set", a.cfg.InterfaceName, "peer", client.PublicKey, "preshared-key", client.PSKPath, "allowed-ips", client.Address+"/32"); err != nil {
			return errors.New("failed to restore a runtime WireGuard peer")
		}
	}
	return nil
}

func (a *API) listClients(w http.ResponseWriter, _ *http.Request) {
	a.mu.Lock()
	defer a.mu.Unlock()
	type safeClient struct {
		PublicKey string \`json:"publicKey"\`
		Address string \`json:"address"\`
		Name string \`json:"name"\`
		CreatedAt time.Time \`json:"createdAt"\`
	}
	out := make([]safeClient, 0, len(a.state.Clients))
	for _, c := range a.state.Clients { out = append(out, safeClient{c.PublicKey,c.Address,c.Name,c.CreatedAt}) }
	writeJSON(w, http.StatusOK, out)
}

func (a *API) allocateAddress() (string, error) {
	_, network, err := net.ParseCIDR(a.cfg.ClientCIDR)
	if err != nil { return "", err }
	base := network.IP.To4()
	ones, bits := network.Mask.Size()
	if base == nil || bits != 32 || ones > 30 { return "", errors.New("client CIDR must leave at least two host bits") }
	used := make(map[string]bool, len(a.state.Clients)+1)
	for _, c := range a.state.Clients { used[c.Address] = true }
	first := binaryIPv4(base)
	count := uint64(1) << uint(32-ones)
	for offset := uint64(2); offset < count-1; offset++ {
		ip := ipv4FromUint(first + uint32(offset))
		candidate := ip.String()
		if ip.IsPrivate() && !used[candidate] && candidate != a.cfg.DNSAddress { return candidate, nil }
	}
	return "", errors.New("address pool exhausted")
}

func (a *API) loadState() error {
	if err := os.MkdirAll(filepath.Dir(a.cfg.StatePath), 0700); err != nil { return err }
	data, err := os.ReadFile(a.cfg.StatePath)
	if errors.Is(err, os.ErrNotExist) { a.state = state{Clients:[]Client{}}; return nil }
	if err != nil { return err }
	if err := json.Unmarshal(data, &a.state); err != nil { return err }
	if a.state.Clients == nil { a.state.Clients = []Client{} }
	return nil
}

func (a *API) saveState() error {
	sort.Slice(a.state.Clients, func(i,j int) bool { return a.state.Clients[i].Address < a.state.Clients[j].Address })
	data, err := json.MarshalIndent(a.state, "", "  ")
	if err != nil { return err }
	if err := os.MkdirAll(filepath.Dir(a.cfg.StatePath), 0700); err != nil { return err }
	temp := a.cfg.StatePath + ".tmp"
	_ = os.Remove(temp)
	if err := writeSecretFile(temp, string(data)); err != nil { return err }
	return os.Rename(temp, a.cfg.StatePath)
}

func writeSecretFile(path, content string) error {
	f, err := os.OpenFile(path, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0600)
	if err != nil { return err }
	ok := false
	defer func(){ _ = f.Close(); if !ok { _ = os.Remove(path) } }()
	if _, err := io.WriteString(f, content); err != nil { return err }
	if err := f.Sync(); err != nil { return err }
	ok = true
	return nil
}

func ValidatePublicKey(value string) (string, error) {
	raw, err := base64.StdEncoding.DecodeString(strings.TrimSpace(value))
	if err != nil || len(raw) != 32 { return "", errors.New("public key must be a 32-byte WireGuard base64 key") }
	allZero := true
	for _, b := range raw { if b != 0 { allZero = false; break } }
	if allZero { return "", errors.New("zero public keys are not allowed") }
	return base64.StdEncoding.EncodeToString(raw), nil
}

func binaryIPv4(ip net.IP) uint32 {
	v := ip.To4()
	return uint32(v[0])<<24 | uint32(v[1])<<16 | uint32(v[2])<<8 | uint32(v[3])
}

func ipv4FromUint(v uint32) net.IP { return net.IPv4(byte(v>>24),byte(v>>16),byte(v>>8),byte(v)) }

func ensureEOF(decoder *json.Decoder) error {
	var extra any
	if err := decoder.Decode(&extra); !errors.Is(err, io.EOF) {
		if err == nil { return errors.New("trailing JSON value") }
		return err
	}
	return nil
}

func writeError(w http.ResponseWriter, status int, message string) { writeJSON(w,status,map[string]string{"error":message}) }
func writeJSON(w http.ResponseWriter, status int, value any) {
	w.Header().Set("Content-Type","application/json; charset=utf-8")
	w.WriteHeader(status)
	_ = json.NewEncoder(w).Encode(value)
}
