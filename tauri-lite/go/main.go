package main

import (
	"context"
	"encoding/json"
	"fmt"
	"io"
	"os"
	"strings"
	"time"

	"github.com/getlantern/radiance/ipc"
	"github.com/getlantern/radiance/vpn"
)

func main() {
	if len(os.Args) != 2 { fail("one bridge operation is required") }
	request := map[string]json.RawMessage{}
	input, err := io.ReadAll(io.LimitReader(os.Stdin, 2<<20))
	if err != nil { fail("cannot read engine request") }
	if len(input) > 0 {
		if err := json.Unmarshal(input, &request); err != nil { fail("invalid engine request") }
	}
	ctx, cancel := context.WithTimeout(context.Background(), 60*time.Second)
	defer cancel()
	client := ipc.NewClient()
	defer client.Close()

	var result any
	switch os.Args[1] {
	case "status":
		result, err = readStatus(ctx, client)
	case "servers":
		result, err = readServers(ctx, client)
	case "connect":
		result, err = connect(ctx, client, rawString(request, "tag"))
	case "disconnect":
		err = client.DisconnectVPN(ctx)
		result = map[string]any{"ok": err == nil}
	case "add-urls":
		result, err = addURLs(ctx, client, rawStrings(request, "urls"))
	case "remove":
		tags := rawStrings(request, "tags")
		if len(tags) == 0 || len(tags) > 100 { fail("one or more server tags are required") }
		err = client.RemoveServers(ctx, tags)
		result = map[string]any{"removed": tags}
	default:
		fail("unsupported bridge operation")
	}
	if err != nil { fail(err.Error()) }
	if err := json.NewEncoder(os.Stdout).Encode(result); err != nil { fail("cannot write engine response") }
}

func rawString(value map[string]json.RawMessage, key string) string {
	var result string
	_ = json.Unmarshal(value[key], &result)
	return result
}
func rawStrings(value map[string]json.RawMessage, key string) []string {
	var result []string
	_ = json.Unmarshal(value[key], &result)
	return result
}
func readStatus(ctx context.Context, client *ipc.Client) (map[string]any, error) {
	status, err := client.VPNStatus(ctx)
	if err != nil { return nil, err }
	result := map[string]any{"status": string(status)}
	if status == vpn.Connected {
		selected, exists, err := client.SelectedServer(ctx)
		if err != nil { return nil, err }
		if exists && selected != nil {
			latency := uint32(0)
			if selected.SelectionHistory != nil { latency = selected.SelectionHistory.LatestSuccessDelay() }
			result["server"] = selected.Tag
			result["city"] = selected.Location.City
			result["country"] = selected.Location.Country
			result["location"] = strings.Trim(strings.Join([]string{selected.Location.City, selected.Location.Country}, ", "), ", ")
			result["latency_ms"] = latency
		}
	}
	return result, nil
}
func readServers(ctx context.Context, client *ipc.Client) ([]map[string]any, error) {
	servers, err := client.Servers(ctx)
	if err != nil { return nil, err }
	result := make([]map[string]any, 0, len(servers))
	for _, server := range servers {
		if server == nil { continue }
		item := map[string]any{"tag":server.Tag,"type":server.Type,"city":server.Location.City,"country":server.Location.Country,"is_private":!server.IsLantern}
		if server.SelectionHistory != nil { item["latency_ms"] = server.SelectionHistory.LatestSuccessDelay() }
		result = append(result, item)
	}
	return result, nil
}
func connect(ctx context.Context, client *ipc.Client, tag string) (map[string]any, error) {
	tag = strings.TrimSpace(tag)
	if tag == "" { tag = "auto" }
	status, err := client.VPNStatus(ctx)
	if err != nil { return nil, err }
	switch status {
	case vpn.Connected:
		err = client.SelectServer(ctx, tag)
	case vpn.Disconnected:
		err = client.ConnectVPN(ctx, tag)
	default:
		return nil, fmt.Errorf("VPN engine is busy: %s", status)
	}
	if err != nil { return nil, err }
	return readStatus(ctx, client)
}
func addURLs(ctx context.Context, client *ipc.Client, urls []string) (map[string]any, error) {
	clean := make([]string, 0, len(urls))
	for _, url := range urls {
		if value := strings.TrimSpace(url); value != "" { clean = append(clean, value) }
	}
	if len(clean) == 0 || len(clean) > 100 { return nil, fmt.Errorf("add between 1 and 100 supported server links") }
	for _, value := range clean {
		if strings.Contains(strings.ToLower(value), "[interface]") {
			if len(clean) != 1 { return nil, fmt.Errorf("import a WireGuard .conf by itself, not mixed with URL links") }
			config, err := parseWireGuardProfile(value)
			if err != nil { return nil, err }
			added, err := client.AddServersByJSON(ctx, config)
			if err != nil { return nil, fmt.Errorf("import WireGuard profile: %w", err) }
			return map[string]any{"added": added}, nil
		}
	}
	added, err := client.AddServersByURL(ctx, clean, false)
	if err != nil { return nil, err }
	return map[string]any{"added": added}, nil
}
func fail(message string) { fmt.Fprintln(os.Stderr, message); os.Exit(1) }