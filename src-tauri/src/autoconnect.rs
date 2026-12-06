use std::path::Path;

pub fn is_running() -> bool {
    platform::is_running()
}

pub fn auto_enabled() -> Result<bool, String> {
    platform::auto_enabled()
}

pub fn connect(profile_path: &Path) -> Result<(), String> {
    platform::connect(profile_path)
}

pub fn disconnect() -> Result<(), String> {
    platform::disconnect()
}

pub fn enable_auto(profile_path: &Path) -> Result<(), String> {
    platform::enable_auto(profile_path)
}

pub fn disable_auto() -> Result<(), String> {
    platform::disable_auto()
}

pub fn wipe() -> Result<(), String> {
    platform::wipe()
}

#[cfg(target_os = "windows")]
mod platform {
    use super::*;
    use std::path::PathBuf;
    use std::process::Command;

    const SERVICE: &str = "WireGuardTunnel$nvpn0";

    fn wireguard_binary() -> Result<PathBuf, String> {
        for root in [
            std::env::var_os("ProgramFiles").map(PathBuf::from),
            std::env::var_os("ProgramFiles(x86)").map(PathBuf::from),
        ].into_iter().flatten() {
            let candidate = root.join("WireGuard").join("wireguard.exe");
            if candidate.is_file() {
                return Ok(candidate);
            }
        }
        Err("Install the official WireGuard for Windows application first.".into())
    }

    fn service_control_binary() -> PathBuf {
        let root = std::env::var_os("SystemRoot").map(PathBuf::from)
            .unwrap_or_else(|| PathBuf::from(r"C:\Windows"));
        root.join("System32").join("sc.exe")
    }

    fn ps_literal(value: &str) -> String {
        format!("'{}'", value.replace('\'', "''"))
    }

    fn run_elevated(program: &Path, args: &[&str], action: &str) -> Result<(), String> {
        let executable = program.to_str().ok_or("Invalid Windows executable path.")?;
        let arguments = args.iter().map(|arg| ps_literal(arg)).collect::<Vec<_>>().join(", ");
        let script = format!(
            "$p = Start-Process -FilePath {} -ArgumentList @({}) -Verb RunAs -Wait -PassThru; exit $p.ExitCode",
            ps_literal(executable),
            arguments
        );
        let output = Command::new("powershell.exe")
            .args(["-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", &script])
            .output()
            .map_err(|e| format!("Could not request Windows administrator permission for {action}: {e}"))?;
        if !output.status.success() {
            let detail = String::from_utf8_lossy(&output.stderr)
                .trim()
                .chars()
                .take(220)
                .collect::<String>();
            return Err(if detail.is_empty() {
                format!("{action} was cancelled or denied by Windows.")
            } else {
                format!("{action} failed: {detail}")
            });
        }
        Ok(())
    }

    fn service_query(args: &[&str]) -> Option<String> {
        let output = Command::new(service_control_binary()).args(args).output().ok()?;
        Some(format!(
            "{}{}",
            String::from_utf8_lossy(&output.stdout),
            String::from_utf8_lossy(&output.stderr)
        ))
    }

    fn service_exists() -> bool {
        service_query(&["query", SERVICE])
            .map(|text| !text.contains("1060") && !text.contains("does not exist"))
            .unwrap_or(false)
    }

    pub fn is_running() -> bool {
        service_query(&["query", SERVICE])
            .map(|text| text.contains("RUNNING"))
            .unwrap_or(false)
    }

    pub fn auto_enabled() -> Result<bool, String> {
        if !service_exists() {
            return Ok(false);
        }
        let text = service_query(&["qc", SERVICE])
            .ok_or("Could not read the N-VPN Windows tunnel service.")?;
        Ok(text.contains("AUTO_START"))
    }

    fn install_service(profile_path: &Path) -> Result<(), String> {
        if service_exists() {
            return Ok(());
        }
        let wireguard = wireguard_binary()?;
        let path = profile_path.to_str().ok_or("Invalid tunnel profile path.")?;
        let quoted_path = format!("\"{path}\"");
        run_elevated(
            &wireguard,
            &["/installtunnelservice", &quoted_path],
            "WireGuard tunnel installation"
        )
    }

    fn set_start_mode(mode: &str) -> Result<(), String> {
        if !service_exists() {
            return Ok(());
        }
        run_elevated(
            &service_control_binary(),
            &["config", SERVICE, "start=", mode],
            "N-VPN Windows service startup configuration"
        )
    }

    fn start_service() -> Result<(), String> {
        if is_running() {
            return Ok(());
        }
        run_elevated(
            &service_control_binary(),
            &["start", SERVICE],
            "N-VPN WireGuard tunnel startup"
        )
    }

    pub fn connect(profile_path: &Path) -> Result<(), String> {
        // Preserve the user's explicit boot setting, but always refresh the
        // WireGuard service from the currently imported profile.
        let preserve_auto = if service_exists() { auto_enabled()? } else { false };
        if service_exists() {
            let wireguard = wireguard_binary()?;
            run_elevated(
                &wireguard,
                &["/uninstalltunnelservice", "nvpn0"],
                "Refreshing the N-VPN WireGuard service profile"
            )?;
        }
        install_service(profile_path)?;
        set_start_mode(if preserve_auto { "auto" } else { "demand" })?;
        start_service()
    }

    pub fn disconnect() -> Result<(), String> {
        if !service_exists() {
            return Ok(());
        }
        let wireguard = wireguard_binary()?;
        run_elevated(
            &wireguard,
            &["/uninstalltunnelservice", "nvpn0"],
            "WireGuard tunnel removal"
        )
    }

    pub fn enable_auto(profile_path: &Path) -> Result<(), String> {
        install_service(profile_path)?;
        set_start_mode("auto")?;
        start_service()
    }

    pub fn disable_auto() -> Result<(), String> {
        // Keep an already connected tunnel and its WireGuard firewall active;
        // only remove the boot-start behavior. Disconnect remains a separate action.
        set_start_mode("demand")
    }

    pub fn wipe() -> Result<(), String> {
        disconnect()
    }
}

#[cfg(target_os = "linux")]
mod platform {
    use super::*;
    use std::io::Write;
    use std::path::PathBuf;
    use std::process::{Command, Stdio};

    const ROOT_SCRIPT: &str = r#"set -euo pipefail
ACTION="$1"
TMP=""
cleanup() {
  if [[ -n "$TMP" ]]; then rm -f "$TMP"; fi
}
trap cleanup EXIT

if [[ "$ACTION" == "start" || "$ACTION" == "enable" ]]; then
  TMP="$(mktemp)"
  cat > "$TMP"
  chmod 0600 "$TMP"

  if grep -Eq '^(PreUp|PostUp|PreDown|PostDown|SaveConfig)[[:space:]]*=' "$TMP"; then
    echo "Unsafe WireGuard hook directives are not permitted in an N-VPN profile." >&2
    exit 20
  fi
  if [[ "$(grep -c '^\[Interface\]$' "$TMP")" -ne 1 || "$(grep -c '^\[Peer\]$' "$TMP")" -ne 1 ]]; then
    echo "The N-VPN profile must contain one interface and one Entry peer." >&2
    exit 21
  fi
  grep -q '^AllowedIPs = 0.0.0.0/0, ::/0$' "$TMP" || {
    echo "N-VPN requires full IPv4 and IPv6 routing through WireGuard." >&2
    exit 22
  }

  WG_QUICK="$(command -v wg-quick)"
  NFT="$(command -v nft)"
  if grep -q '^DNS[[:space:]]*=' "$TMP" && ! command -v resolvconf >/dev/null 2>&1; then
    echo "Install resolvconf to apply the private VPN DNS setting." >&2
    exit 23
  fi

  install -d -o root -g root -m 0700 /etc/wireguard /etc/nvpn
  install -o root -g root -m 0600 "$TMP" /etc/wireguard/nvpn0.conf

  cat > /etc/nvpn/nvpn-killswitch.nft <<'NFT'
table inet nvpn_killswitch {
  chain output {
    type filter hook output priority -300; policy drop;
    oifname "lo" accept
    oifname "nvpn0" accept
    meta mark 51820 accept
    udp sport 68 udp dport 67 accept
    meta l4proto udp udp sport 546 udp dport 547 accept
    icmpv6 type { nd-router-solicit, nd-neighbor-solicit, nd-neighbor-advert } accept
  }
}
NFT
  chmod 0600 /etc/nvpn/nvpn-killswitch.nft
  chown root:root /etc/nvpn/nvpn-killswitch.nft

  cat > /etc/systemd/system/nvpn-killswitch.service <<EOF
[Unit]
Description=N-VPN system-wide fail-closed firewall
DefaultDependencies=yes
After=local-fs.target
Wants=network-pre.target
Before=network-pre.target

[Service]
Type=oneshot
RemainAfterExit=yes
ExecStartPre=/bin/bash -c "$NFT list table inet nvpn_killswitch >/dev/null 2>&1 && $NFT delete table inet nvpn_killswitch || true"
ExecStart=$NFT -f /etc/nvpn/nvpn-killswitch.nft
ExecStop=$NFT delete table inet nvpn_killswitch

[Install]
RequiredBy=network-pre.target
EOF

  cat > /etc/systemd/system/nvpn-tunnel.service <<EOF
[Unit]
Description=N-VPN WireGuard full-tunnel service
Requires=nvpn-killswitch.service
After=nvpn-killswitch.service network-pre.target
Wants=network-pre.target
Before=network-online.target

[Service]
Type=oneshot
RemainAfterExit=yes
ExecStart=$WG_QUICK up nvpn0
ExecStop=$WG_QUICK down nvpn0
TimeoutStartSec=90
TimeoutStopSec=30

[Install]
WantedBy=multi-user.target
EOF

  chmod 0644 /etc/systemd/system/nvpn-killswitch.service /etc/systemd/system/nvpn-tunnel.service
  systemctl daemon-reload

  if [[ "$ACTION" == "enable" ]]; then
    systemctl enable nvpn-killswitch.service nvpn-tunnel.service
  fi
  # Repair a missing nftables table without stopping an existing guard.
  if ! "$NFT" list table inet nvpn_killswitch >/dev/null 2>&1; then
    systemctl restart nvpn-killswitch.service
  else
    systemctl start nvpn-killswitch.service
  fi
  # Restart only the WireGuard interface; never remove the active kill switch.
  systemctl restart nvpn-tunnel.service
  exit 0
fi

case "$ACTION" in
  disable)
    systemctl disable nvpn-tunnel.service nvpn-killswitch.service
    ;;
  stop)
    systemctl stop nvpn-tunnel.service nvpn-killswitch.service
    ;;
  wipe)
    systemctl disable --now nvpn-tunnel.service nvpn-killswitch.service || true
    rm -f /etc/systemd/system/nvpn-tunnel.service
    rm -f /etc/systemd/system/nvpn-killswitch.service
    rm -f /etc/nvpn/nvpn-killswitch.nft
    rm -f /etc/wireguard/nvpn0.conf
    systemctl daemon-reload
    rmdir /etc/nvpn 2>/dev/null || true
    ;;
  *)
    echo "Unknown N-VPN system service action." >&2
    exit 2
    ;;
esac
"#;

    fn run_pkexec(action: &str, config: Option<&str>) -> Result<(), String> {
        let mut child = Command::new("pkexec")
            .arg("/bin/bash")
            .arg("-c")
            .arg(ROOT_SCRIPT)
            .arg("nvpn-control")
            .arg(action)
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::piped())
            .spawn()
            .map_err(|e| format!("Could not request Linux administrator permission for N-VPN: {e}"))?;

        if let Some(input) = config {
            child.stdin.take().ok_or("Could not pass the tunnel profile to the system service installer.")?
                .write_all(input.as_bytes())
                .map_err(|e| format!("Could not pass the tunnel profile to the system service installer: {e}"))?;
        } else {
            drop(child.stdin.take());
        }

        let output = child.wait_with_output()
            .map_err(|e| format!("Could not finish the privileged N-VPN operation: {e}"))?;
        if !output.status.success() {
            let detail = String::from_utf8_lossy(&output.stderr)
                .trim()
                .chars()
                .take(260)
                .collect::<String>();
            return Err(if detail.is_empty() {
                "Linux administrator permission was cancelled or the N-VPN service operation failed.".into()
            } else {
                detail
            });
        }
        Ok(())
    }

    pub fn is_running() -> bool {
        let service_active = Command::new("systemctl")
            .args(["is-active", "--quiet", "nvpn-tunnel.service"])
            .status()
            .map(|s| s.success())
            .unwrap_or(false);
        if !service_active {
            return false;
        }
        let wg = ["/usr/bin/wg", "/usr/sbin/wg", "/bin/wg"]
            .iter()
            .map(PathBuf::from)
            .find(|path| path.is_file());
        wg.map(|path| {
            Command::new(path)
                .args(["show", "nvpn0"])
                .status()
                .map(|status| status.success())
                .unwrap_or(false)
        }).unwrap_or(false)
    }

    pub fn auto_enabled() -> Result<bool, String> {
        let tunnel = Command::new("systemctl")
            .args(["is-enabled", "--quiet", "nvpn-tunnel.service"])
            .status()
            .map_err(|e| format!("Could not read the N-VPN systemd service: {e}"))?
            .success();
        let firewall = Command::new("systemctl")
            .args(["is-enabled", "--quiet", "nvpn-killswitch.service"])
            .status()
            .map_err(|e| format!("Could not read the N-VPN kill-switch service: {e}"))?
            .success();
        Ok(tunnel && firewall)
    }

    pub fn connect(profile_path: &Path) -> Result<(), String> {
        let config = std::fs::read_to_string(profile_path)
            .map_err(|e| format!("Could not read the imported WireGuard profile: {e}"))?;
        run_pkexec("start", Some(&config))
    }

    pub fn disconnect() -> Result<(), String> {
        run_pkexec("stop", None)
    }

    pub fn enable_auto(profile_path: &Path) -> Result<(), String> {
        let config = std::fs::read_to_string(profile_path)
            .map_err(|e| format!("Could not read the imported WireGuard profile: {e}"))?;
        run_pkexec("enable", Some(&config))
    }

    pub fn disable_auto() -> Result<(), String> {
        // The active tunnel and firewall remain up until the user disconnects.
        run_pkexec("disable", None)
    }

    pub fn wipe() -> Result<(), String> {
        run_pkexec("wipe", None)
    }
}
