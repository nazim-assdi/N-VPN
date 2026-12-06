#!/usr/bin/env python3
"""Provision N-VPN WireGuard gateways on Hetzner Cloud.

This script creates billable cloud resources only when --confirm CREATE is supplied.
It never imports endpoints or credentials from third-party VPN providers.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import ipaddress
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

API_BASE = "https://api.hetzner.cloud/v1"
ROOT = Path(__file__).resolve().parent
LOCATION_FILE = ROOT / "locations.json"
BOOTSTRAP_FILE = ROOT / "bootstrap.sh"
ENROLL_FILE = ROOT / "enroll-client.sh"
VERIFY_FILE = ROOT / "verify-gateway.sh"

def load_locations() -> dict[str, dict[str, str]]:
    payload = json.loads(LOCATION_FILE.read_text(encoding="utf-8"))
    return {item["id"]: item for item in payload["locations"]}

LOCATIONS = load_locations()

class ProvisionError(RuntimeError):
    pass

class HetznerAPI:
    def __init__(self, token: str):
        if not token or len(token) < 20:
            raise ProvisionError("HCLOUD_TOKEN is missing or invalid.")
        self.token = token

    def request(self, method: str, path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
        data = None if body is None else json.dumps(body).encode("utf-8")
        request = urllib.request.Request(
            API_BASE + path,
            data=data,
            method=method,
            headers={
                "Authorization": "Bearer " + self.token,
                "Content-Type": "application/json",
                "User-Agent": "N-VPN-location-provisioner/1.0",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=40) as response:
                raw = response.read()
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            detail = detail.replace(self.token, "[redacted]")[:1200]
            raise ProvisionError(f"Hetzner API {method} {path} returned HTTP {exc.code}: {detail}") from None
        except (urllib.error.URLError, TimeoutError) as exc:
            raise ProvisionError(f"Hetzner API request failed: {exc}") from None
        if not raw:
            return {}
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            raise ProvisionError("Hetzner API returned invalid JSON.") from None

    def list_all(self, endpoint: str, collection: str, extra_query: dict[str, str] | None = None) -> list[dict[str, Any]]:
        result: list[dict[str, Any]] = []
        page = 1
        while True:
            query = {"per_page": "50", "page": str(page)}
            if extra_query:
                query.update(extra_query)
            response = self.request("GET", endpoint + "?" + urllib.parse.urlencode(query))
            result.extend(response.get(collection, []))
            pagination = response.get("meta", {}).get("pagination", {})
            next_page = pagination.get("next_page")
            if not next_page:
                return result
            page = int(next_page)

def parse_cidrs(raw: str) -> list[str]:
    try:
        values = json.loads(raw)
    except json.JSONDecodeError:
        raise ProvisionError("NVPN_SSH_ALLOWED_CIDRS must be a JSON array of CIDR ranges.") from None
    if not isinstance(values, list) or not values:
        raise ProvisionError("At least one administrator SSH CIDR is required.")
    parsed: list[str] = []
    for value in values:
        if not isinstance(value, str):
            raise ProvisionError("Each SSH allowlist item must be a CIDR string.")
        try:
            parsed.append(str(ipaddress.ip_network(value, strict=False)))
        except ValueError:
            raise ProvisionError(f"Invalid administrator SSH CIDR: {value}") from None
    return sorted(set(parsed))

def validate_ssh_key(value: str) -> str:
    key = value.strip()
    parts = key.split()
    if len(parts) < 2 or parts[0] != "ssh-ed25519":
        raise ProvisionError("NVPN_SSH_PUBLIC_KEY must be an OpenSSH Ed25519 public key.")
    try:
        blob = base64.b64decode(parts[1], validate=True)
    except (ValueError, base64.binascii.Error):
        raise ProvisionError("NVPN_SSH_PUBLIC_KEY contains invalid base64 data.") from None
    # SSH wire format: uint32(11) + 'ssh-ed25519' + uint32(32) + 32-byte key.
    if (len(blob) != 51 or blob[:4] != bytes.fromhex("0000000b")
            or blob[4:15] != b"ssh-ed25519" or blob[15:19] != bytes.fromhex("00000020")):
        raise ProvisionError("NVPN_SSH_PUBLIC_KEY is not a valid 32-byte Ed25519 key.")
    if not any(blob[19:]):
        raise ProvisionError("NVPN_SSH_PUBLIC_KEY must not contain an all-zero key.")
    return " ".join(parts[:2]) + ((" " + " ".join(parts[2:])) if len(parts) > 2 else "")

def render_user_data(location: dict[str, str]) -> str:
    bootstrap = BOOTSTRAP_FILE.read_text(encoding="utf-8")
    enroll = ENROLL_FILE.read_text(encoding="utf-8")
    verify = VERIFY_FILE.read_text(encoding="utf-8")
    substitutions = {
        "@@LOCATION_ID@@": location["id"],
        "@@CITY@@": location["city"],
        "@@COUNTRY@@": location["country"],
        "@@COUNTRY_CODE@@": location["countryCode"],
    }
    for marker, value in substitutions.items():
        bootstrap = bootstrap.replace(marker, value)
    files = [
        ("/usr/local/sbin/nvpn-bootstrap", bootstrap),
        ("/usr/local/sbin/nvpn-enroll-client", enroll),
        ("/usr/local/sbin/nvpn-verify-gateway", verify),
    ]
    lines = ["#cloud-config", "package_update: false", "write_files:"]
    for path, content in files:
        encoded = base64.b64encode(content.encode("utf-8")).decode("ascii")
        lines.extend([
            f"  - path: {path}",
            "    owner: root:root",
            "    permissions: '0750'",
            "    encoding: b64",
            f"    content: {encoded}",
        ])
    lines.extend([
        "runcmd:",
        "  - [bash, /usr/local/sbin/nvpn-bootstrap]",
    ])
    return "\n".join(lines) + "\n"

def ensure_ssh_key(api: HetznerAPI, public_key: str) -> int:
    fingerprint = hashlib.sha256(public_key.encode("utf-8")).hexdigest()[:10]
    name = "nvpn-admin-" + fingerprint
    for item in api.list_all("/ssh_keys", "ssh_keys"):
        if item.get("name") == name:
            if item.get("public_key", "").strip() != public_key:
                raise ProvisionError("An SSH key with the managed name exists but its public key does not match.")
            return int(item["id"])
    response = api.request("POST", "/ssh_keys", {
        "name": name,
        "public_key": public_key,
        "labels": {"nvpn-managed": "true"},
    })
    return int(response["ssh_key"]["id"])

def ensure_firewall(api: HetznerAPI, ssh_cidrs: list[str]) -> int:
    rules = [
        {
            "direction": "in",
            "protocol": "tcp",
            "port": "22",
            "source_ips": ssh_cidrs,
            "description": "N-VPN administrator SSH - restricted source CIDRs",
        },
        {
            "direction": "in",
            "protocol": "udp",
            "port": "51820",
            "source_ips": ["0.0.0.0/0", "::/0"],
            "description": "N-VPN WireGuard client tunnel",
        },
        {
            "direction": "in",
            "protocol": "icmp",
            "source_ips": ["0.0.0.0/0", "::/0"],
            "description": "ICMP diagnostics and path MTU discovery",
        },
    ]
    digest = hashlib.sha256(json.dumps(ssh_cidrs, separators=(",", ":")).encode()).hexdigest()[:10]
    name = "nvpn-ingress-" + digest
    for item in api.list_all("/firewalls", "firewalls"):
        if item.get("name") == name:
            existing = item.get("rules", [])
            for expected in rules:
                match = next((rule for rule in existing
                              if rule.get("direction") == expected["direction"]
                              and rule.get("protocol") == expected["protocol"]
                              and rule.get("port") == expected.get("port")), None)
                if not match or sorted(match.get("source_ips", [])) != sorted(expected["source_ips"]):
                    raise ProvisionError("The existing managed firewall does not match the requested safe ingress rules.")
            return int(item["id"])
    response = api.request("POST", "/firewalls", {
        "name": name,
        "labels": {"nvpn-managed": "true"},
        "rules": rules,
    })
    return int(response["firewall"]["id"])

def wait_for_server_action(api: HetznerAPI, action: dict[str, Any]) -> None:
    action_id = action.get("id")
    if not action_id:
        return
    for _ in range(90):
        response = api.request("GET", f"/actions/{action_id}")
        current = response.get("action", {})
        status = current.get("status")
        if status == "success":
            return
        if status == "error":
            raise ProvisionError("Hetzner reported an error while creating a VPN gateway.")
        time.sleep(4)
    raise ProvisionError("Timed out while waiting for the Hetzner server creation action.")

def get_managed_servers(api: HetznerAPI) -> dict[str, dict[str, Any]]:
    servers = api.list_all("/servers", "servers", {"label_selector": "nvpn-managed=true"})
    result: dict[str, dict[str, Any]] = {}
    for server in servers:
        location_id = server.get("labels", {}).get("nvpn-location")
        if location_id in LOCATIONS:
            result[location_id] = server
    return result

def provision(args: argparse.Namespace) -> dict[str, Any]:
    if args.confirm != "CREATE":
        raise ProvisionError("Billable provisioning was blocked. Re-run only after explicitly supplying --confirm CREATE.")
    token = os.environ.get("HCLOUD_TOKEN", "")
    public_key = validate_ssh_key(os.environ.get("NVPN_SSH_PUBLIC_KEY", ""))
    ssh_cidrs = parse_cidrs(os.environ.get("NVPN_SSH_ALLOWED_CIDRS", ""))
    api = HetznerAPI(token)

    selected = list(LOCATIONS) if args.location == "all" else [args.location]
    available = {item.get("name") for item in api.list_all("/locations", "locations")}
    missing = [location for location in selected if location not in available]
    if missing:
        raise ProvisionError("The Hetzner account does not currently expose locations: " + ", ".join(missing))

    ssh_key_id = ensure_ssh_key(api, public_key)
    firewall_id = ensure_firewall(api, ssh_cidrs)
    existing = get_managed_servers(api)
    registry: dict[str, Any] = {
        "provider": "Hetzner Cloud",
        "generatedAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "notice": "Provisioned cloud endpoints; bootstrap and client tunnel handshake still require verification.",
        "locations": [],
    }

    for location_id in selected:
        location = LOCATIONS[location_id]
        server = existing.get(location_id)
        if server is None:
            payload = {
                "name": "nvpn-" + location_id,
                "server_type": (location["recommendedServerType"] if args.server_type == "auto" else args.server_type),
                "image": "ubuntu-24.04",
                "location": location_id,
                "ssh_keys": [ssh_key_id],
                "firewalls": [{"firewall": firewall_id}],
                "public_net": {"enable_ipv4": True, "enable_ipv6": True},
                "labels": {
                    "nvpn-managed": "true",
                    "nvpn-location": location_id,
                    "nvpn-purpose": "wireguard-gateway",
                },
                "user_data": render_user_data(location),
            }
            response = api.request("POST", "/servers", payload)
            server = response.get("server")
            if not server:
                raise ProvisionError(f"Hetzner did not return a server object for location {location_id}.")
            wait_for_server_action(api, response.get("action", {}))
            existing[location_id] = server
        elif server.get("status") != "running":
            raise ProvisionError(
                f"Managed server nvpn-{location_id} exists but is {server.get('status')}; "
                "inspect it in Hetzner Console before retrying."
            )

        server_id = int(server["id"])
        latest = api.request("GET", f"/servers/{server_id}").get("server", server)
        public_net = latest.get("public_net", {})
        ipv4 = public_net.get("ipv4", {}).get("ip")
        ipv6 = public_net.get("ipv6", {}).get("ip")
        entry = {
            **location,
            "provider": "Hetzner Cloud",
            "serverId": server_id,
            "serverName": latest.get("name", "nvpn-" + location_id),
            "serverType": latest.get("server_type", {}).get("name", (location["recommendedServerType"] if args.server_type == "auto" else args.server_type)),
            "publicIPv4": ipv4,
            "publicIPv6": ipv6,
            "endpoint": f"{ipv4}:51820" if ipv4 else None,
            "state": "provisioned-bootstrap-pending",
            "clientTunnelVerified": False,
        }
        registry["locations"].append(entry)
        print(f"{location_id}: {entry['city']}, {entry['country']} - {entry['endpoint'] or 'public IP pending'}")

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(registry, indent=2) + "\n", encoding="utf-8")
    print(f"Registry written to {output}")
    return registry

def make_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Provision real N-VPN WireGuard gateways on Hetzner Cloud.")
    parser.add_argument("--location", choices=[*LOCATIONS.keys(), "all"], default="sin")
    parser.add_argument("--server-type", default="auto")
    parser.add_argument("--confirm", default="NO")
    parser.add_argument("--output", default="artifacts/nvpn-location-registry.json")
    parser.add_argument("--dry-run", action="store_true")
    return parser

def main() -> int:
    args = make_parser().parse_args()
    if args.server_type != "auto" and not re.fullmatch(r"[a-z0-9]{2,16}", args.server_type):
        print("Invalid Hetzner server type name.", file=sys.stderr)
        return 2
    if args.dry_run:
        selected = LOCATIONS.values() if args.location == "all" else [LOCATIONS[args.location]]
        for item in selected:
            server_type = item["recommendedServerType"] if args.server_type == "auto" else args.server_type
            print(f"PLAN {item['id']}: {item['city']}, {item['country']} ({server_type})")
        print("Dry run only: no API requests and no billable resources created.")
        return 0
    try:
        provision(args)
        return 0
    except ProvisionError as exc:
        print(f"N-VPN provisioning failed: {exc}", file=sys.stderr)
        return 1

if __name__ == "__main__":
    raise SystemExit(main())
