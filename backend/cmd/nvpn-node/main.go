package main

import (
	"context"
	"errors"
	"log"
	"net"
	"net/http"
	"os"
	"os/signal"
	"strconv"
	"strings"
	"syscall"
	"time"

	"github.com/nazim-assdi/N-VPN/backend/internal/nodeapi"
)

func main() {
	cfg, err := loadConfig()
	if err != nil { log.Fatal(err) }

	api, err := nodeapi.New(cfg, nil)
	if err != nil { log.Fatal(err) }
	if err := api.RestorePeers(context.Background()); err != nil {
		log.Fatal("restore runtime peers: ", err)
	}

	server := &http.Server{
		Addr: cfg.ListenAddr,
		Handler: api.Handler(),
		ReadHeaderTimeout: 5 * time.Second,
		ReadTimeout: 10 * time.Second,
		WriteTimeout: 10 * time.Second,
		IdleTimeout: 45 * time.Second,
		MaxHeaderBytes: 16 * 1024,
	}
	listener, err := net.Listen("tcp", cfg.ListenAddr)
	if err != nil { log.Fatal(err) }
	log.Printf("N-VPN node API listening on loopback %s", cfg.ListenAddr)

	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer stop()
	go func() {
		<-ctx.Done()
		shutdown, cancel := context.WithTimeout(context.Background(), 8*time.Second)
		defer cancel()
		_ = server.Shutdown(shutdown)
	}()
	if err := server.Serve(listener); err != nil && !errors.Is(err, http.ErrServerClosed) {
		log.Fatal(err)
	}
}

func loadConfig() (nodeapi.Config, error) {
	maxClients := 4096
	if raw := os.Getenv("NVPN_MAX_CLIENTS"); raw != "" {
		value, err := strconv.Atoi(raw)
		if err != nil { return nodeapi.Config{}, errors.New("NVPN_MAX_CLIENTS must be a number") }
		maxClients = value
	}
	cfg := nodeapi.Config{
		ListenAddr: env("NVPN_LISTEN_ADDR", "127.0.0.1:8088"),
		AdminToken: os.Getenv("NVPN_ADMIN_TOKEN"),
		InterfaceName: env("NVPN_CLIENT_INTERFACE", "wg-client"),
		ExitInterface: env("NVPN_EXIT_INTERFACE", "wg-exit"),
		PublicEndpoint: os.Getenv("NVPN_PUBLIC_ENDPOINT"),
		ExitPeerPublicKey: os.Getenv("NVPN_EXIT_PEER_PUBLIC_KEY"),
		RosenpassUnit: env("NVPN_ROSENPASS_UNIT", "nvpn-rosenpass@entry-exit.service"),
		DNSAddress: env("NVPN_DNS_ADDRESS", "10.64.0.1"),
		Location: env("NVPN_LOCATION", "Assigned VPN gateway"),
		ClientCIDR: env("NVPN_CLIENT_CIDR", "10.64.0.0/16"),
		StatePath: env("NVPN_STATE_PATH", "/run/nvpn/clients.json"),
		PSKDirectory: env("NVPN_PSK_DIRECTORY", "/run/nvpn/psk"),
		MaxClients: maxClients,
	}
	if strings.TrimSpace(cfg.PublicEndpoint) == "" {
		return nodeapi.Config{}, errors.New("NVPN_PUBLIC_ENDPOINT is required")
	}
	return cfg, nil
}

func env(key, fallback string) string {
	if value := strings.TrimSpace(os.Getenv(key)); value != "" { return value }
	return fallback
}
