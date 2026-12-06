#![cfg_attr(not(debug_assertions), deny(unsafe_code))]

use base64::Engine;
use tauri::Manager;
use serde::Serialize;
use std::{
    fs,
    io::Write,
    path::{Path, PathBuf},
    process::{Command, Output, Stdio},
    net::ToSocketAddrs,
};

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
struct DeviceKeyInfo {
    public_key: String,
    fingerprint: String,
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
struct TunnelStatus {
    connected: bool,
    profile_imported: bool,
    location: Option<String>,
    message: String,
}

#[derive(serde::Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct EnrollmentProfile {
    client_public_key: String,
    client_address: String,
    client_ipv6_address: String,
    dns: String,
    endpoint: String,
    server_public_key: String,
    preshared_key: String,
    allowed_ips: Vec<String>,
    mtu: u16,
    #[serde(default, rename = "mode")]
    _mode: Option<String>,
    #[serde(default)]
    location: Option<String>,
}

fn app_directory(app: &tauri::AppHandle) -> Result<PathBuf, String> {
    let mut path = app.path().app_data_dir().map_err(|e| format!("Cannot access secure app-data directory: {e}"))?;
    path.push("tunnel");
    fs::create_dir_all(&path).map_err(|e| format!("Cannot create tunnel storage: {e}"))?;
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        fs::set_permissions(&path, fs::Permissions::from_mode(0o700))
            .map_err(|e| format!("Cannot restrict tunnel storage permissions: {e}"))?;
    }
    Ok(path)
}

fn wg_binary() -> Result<PathBuf, String> {
    #[cfg(target_os = "windows")]
    {
        let roots = [
            std::env::var_os("ProgramFiles").map(PathBuf::from),
            std::env::var_os("ProgramFiles(x86)").map(PathBuf::from),
        ];
        for root in roots.into_iter().flatten() {
            let candidate = root.join("WireGuard").join("wg.exe");
            if candidate.is_file() {
                return Ok(candidate);
            }
        }
        return Err("Install the official WireGuard for Windows application before generating a device key.".into());
    }
    #[cfg(target_os = "macos")]
    {
        for path in ["/opt/homebrew/bin/wg", "/usr/local/bin/wg", "/usr/bin/wg"] {
            let candidate = PathBuf::from(path);
            if candidate.is_file() { return Ok(candidate); }
        }
        return Err("Install official WireGuard tools with Homebrew before generating a device key.".into());
    }
    #[cfg(target_os = "linux")]
    {
        for path in ["/usr/bin/wg", "/usr/sbin/wg", "/bin/wg"] {
            let candidate = PathBuf::from(path);
            if candidate.is_file() { return Ok(candidate); }
        }
        return Err("Install the wireguard-tools package before generating a device key.".into());
    }
    #[cfg(not(any(target_os = "windows", target_os = "macos", target_os = "linux")))]
    {
        Err("Native WireGuard commands for this platform are provided by its platform-specific VPN extension.".into())
    }
}

#[cfg(target_os = "windows")]
fn wireguard_binary() -> Result<PathBuf, String> {
    for root in [std::env::var_os("ProgramFiles"), std::env::var_os("ProgramFiles(x86)")].into_iter().flatten() {
        let candidate = PathBuf::from(root).join("WireGuard").join("wireguard.exe");
        if candidate.is_file() { return Ok(candidate); }
    }
    Err("Official WireGuard for Windows is not installed.".into())
}

fn run_output(program: &Path, args: &[&str]) -> Result<Output, String> {
    Command::new(program).args(args).output()
        .map_err(|e| format!("Could not start {}: {e}", program.display()))
}

fn successful_output(program: &Path, args: &[&str], action: &str) -> Result<Output, String> {
    let output = run_output(program, args)?;
    if !output.status.success() {
        let detail = String::from_utf8_lossy(&output.stderr);
        let safe = detail.trim().chars().take(220).collect::<String>();
        return Err(if safe.is_empty() {
            format!("{action} failed (exit status {}).", output.status)
        } else {
            format!("{action} failed: {safe}")
        });
    }
    Ok(output)
}

#[cfg(target_os = "windows")]
fn powershell_literal(value: &str) -> String {
    format!("'{}'", value.replace('\\'', "''"))
}

#[cfg(target_os = "windows")]
fn run_windows_elevated(program: &Path, args: &[&str], action: &str) -> Result<(), String> {
    let executable = program.to_str().ok_or("Invalid WireGuard executable path.")?;
    let arguments = args.iter().map(|arg| powershell_literal(arg)).collect::<Vec<_>>().join(", ");
    let script = format!(
        "$p = Start-Process -FilePath {} -ArgumentList @({}) -Verb RunAs -Wait -PassThru; exit $p.ExitCode",
        powershell_literal(executable),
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

fn private_key_path(app: &tauri::AppHandle) -> Result<PathBuf, String> {
    Ok(app_directory(app)?.join("device.key"))
}

fn config_path(app: &tauri::AppHandle) -> Result<PathBuf, String> {
    Ok(app_directory(app)?.join("nvpn0.conf"))
}

fn read_private_key(app: &tauri::AppHandle) -> Result<String, String> {
    let path = private_key_path(app)?;
    let value = fs::read_to_string(path).map_err(|_| "Generate a device key before importing your enrollment profile.".to_string())?;
    let value = value.trim().to_string();
    validate_wireguard_key(&value, "device private key")?;
    Ok(value)
}

fn validate_wireguard_key(value: &str, label: &str) -> Result<(), String> {
    let decoded = base64::engine::general_purpose::STANDARD
        .decode(value.trim()).map_err(|_| format!("Invalid {label}."))?;
    if decoded.len() != 32 || decoded.iter().all(|b| *b == 0) {
        return Err(format!("{label} must be a non-zero 32-byte WireGuard key."));
    }
    Ok(())
}

fn validate_ipv4_in_client_pool(cidr: &str) -> Result<(), String> {
    let (ip, mask) = cidr.split_once('/').ok_or("Client address must be an IPv4 CIDR.")?;
    let octets: Vec<u8> = ip.split('.').map(|part| part.parse::<u8>().map_err(|_| "Invalid client IPv4 address.")).collect::<Result<_, _>>()?;
    let prefix = mask.parse::<u8>().map_err(|_| "Invalid client network prefix.")?;
    if octets.len() != 4 || prefix != 32 || octets[0] != 10 || octets[1] != 64 || (octets[2] == 0 && octets[3] == 1) {
        return Err("The assigned address is outside the N-VPN client pool.".into());
    }
    Ok(())
}

fn validate_ipv6_in_client_pool(cidr: &str) -> Result<(), String> {
    let (address, prefix) = cidr.split_once('/').ok_or("Client IPv6 address must be a CIDR.")?;
    if prefix != "128" {
        return Err("Client IPv6 address must use a /128 assignment.".into());
    }
    let ip: std::net::Ipv6Addr = address.parse().map_err(|_| "Invalid client IPv6 address.")?;
    let octets = ip.octets();
    if octets[0..8] != [0xfd, 0x64, 0x00, 0x64, 0, 0, 0, 0] {
        return Err("The assigned IPv6 address is outside the N-VPN ULA pool.".into());
    }
    Ok(())
}

fn validate_endpoint(value: &str) -> Result<(), String> {
    if value.len() > 260 || value.chars().any(|c| c.is_whitespace()) {
        return Err("The Entry endpoint is invalid.".into());
    }
    let (host, port) = if value.starts_with('[') {
        let close = value.find(']').ok_or("Invalid IPv6 endpoint.")?;
        let host = &value[1..close];
        if !host.contains(':') { return Err("Invalid IPv6 endpoint.".into()); }
        let rest = &value[close + 1..];
        let port = rest.strip_prefix(':').ok_or("Endpoint port is missing.")?;
        (host, port)
    } else {
        value.rsplit_once(':').ok_or("Endpoint must include a port.")?
    };
    if host.is_empty() || host.contains('/') || host.contains('@') {
        return Err("Endpoint host is invalid.".into());
    }
    let port_number = port.parse::<u16>().map_err(|_| "Endpoint port is invalid.")?;
    if port_number == 0 { return Err("Endpoint port must be between 1 and 65535.".into()); }
    Ok(())
}

fn write_private_file(path: &Path, value: &str) -> Result<(), String> {
    let mut options = fs::OpenOptions::new();
    options.write(true).create(true).truncate(true);
    #[cfg(unix)]
    {
        use std::os::unix::fs::OpenOptionsExt;
        options.mode(0o600);
    }
    let mut file = options.open(path).map_err(|e| format!("Cannot securely write {}: {e}", path.display()))?;
    file.write_all(value.as_bytes()).map_err(|e| format!("Cannot save secure tunnel data: {e}"))?;
    file.sync_all().map_err(|e| format!("Cannot flush secure tunnel data: {e}"))?;
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        fs::set_permissions(path, fs::Permissions::from_mode(0o600))
            .map_err(|e| format!("Cannot secure tunnel file permissions: {e}"))?;
    }
    Ok(())
}

#[tauri::command]
fn generate_device_key(app: tauri::AppHandle) -> Result<DeviceKeyInfo, String> {
    let path = private_key_path(&app)?;
    if path.exists() { return Err("A device key already exists. Wipe the old profile before creating a new identity.".into()); }
    let wg = wg_binary()?;
    let private_output = successful_output(&wg, &["genkey"], "WireGuard key generation")?;
    let private_key = String::from_utf8(private_output.stdout).map_err(|_| "WireGuard returned an invalid key.".to_string())?.trim().to_string();
    validate_wireguard_key(&private_key, "generated private key")?;

    let mut child = Command::new(&wg).arg("pubkey").stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::piped())
        .spawn().map_err(|e| format!("Could not derive the public key: {e}"))?;
    child.stdin.take().ok_or("Could not open WireGuard key input.")?
        .write_all(private_key.as_bytes()).map_err(|e| format!("Could not derive the public key: {e}"))?;
    let public_output = child.wait_with_output().map_err(|e| format!("Could not derive the public key: {e}"))?;
    if !public_output.status.success() { return Err("WireGuard public-key derivation failed.".into()); }
    let public_key = String::from_utf8(public_output.stdout).map_err(|_| "WireGuard returned an invalid public key.".to_string())?.trim().to_string();
    validate_wireguard_key(&public_key, "generated public key")?;

    write_private_file(&path, &private_key)?;
    let digest = sha256_digest(public_key.as_bytes());
    let fingerprint = digest.iter().take(12).map(|b| format!("{b:02x}")).collect::<Vec<_>>().join(":");
    Ok(DeviceKeyInfo { public_key, fingerprint: format!("SHA256:{fingerprint}") })
}

fn sha256_digest(data: &[u8]) -> [u8; 32] {
    // A compact SHA-256 implementation through the platform's bundled wg tool is
    // not available; this uses the standard sha2 crate via the helper below.
    use sha2::Digest;
    let digest = sha2::Sha256::digest(data);
    let mut output = [0u8; 32];
    output.copy_from_slice(&digest);
    output
}

#[tauri::command]
fn import_enrollment_profile(app: tauri::AppHandle, profile_json: String) -> Result<String, String> {
    if profile_json.len() > 16 * 1024 { return Err("Enrollment profile is too large.".into()); }
    let profile: EnrollmentProfile = serde_json::from_str(&profile_json).map_err(|_| "Enrollment profile JSON is invalid or contains unsupported fields.".to_string())?;
    let private_key = read_private_key(&app)?;
    let wg = wg_binary()?;
    let mut child = Command::new(&wg).arg("pubkey").stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::piped())
        .spawn().map_err(|e| format!("Could not verify this device key: {e}"))?;
    child.stdin.take().ok_or("Could not verify this device key.")?.write_all(private_key.as_bytes())
        .map_err(|e| format!("Could not verify this device key: {e}"))?;
    let local_public = child.wait_with_output().map_err(|e| format!("Could not verify this device key: {e}"))?;
    let local_public = String::from_utf8(local_public.stdout).map_err(|_| "Could not verify this device key.".to_string())?.trim().to_string();
    if local_public != profile.client_public_key { return Err("This enrollment profile belongs to a different device key.".into()); }

    validate_wireguard_key(&profile.server_public_key, "Entry public key")?;
    validate_wireguard_key(&profile.preshared_key, "one-time preshared key")?;
    validate_ipv4_in_client_pool(&profile.client_address)?;
    validate_ipv6_in_client_pool(&profile.client_ipv6_address)?;
    validate_endpoint(&profile.endpoint)?;
    if profile.dns != "10.64.0.1" { return Err("The profile does not use the private N-VPN Exit DNS resolver.".into()); }
    if profile.allowed_ips != ["0.0.0.0/0", "::/0"] { return Err("The profile must route both IPv4 and IPv6 through the tunnel.".into()); }
    if !(1280..=1420).contains(&profile.mtu) { return Err("The profile MTU is outside the supported range.".into()); }
    let location = profile.location.as_deref().unwrap_or("Assigned VPN gateway").trim();
    if location.len() > 80 || location.chars().any(|c| c == '\n' || c == '\r') { return Err("The VPN location label is invalid.".into()); }

    let resolved_endpoint = profile.endpoint.to_socket_addrs()
        .map_err(|_| "The Entry endpoint could not be resolved before activating the kill switch.".to_string())?
        .next()
        .ok_or("The Entry endpoint returned no usable IP address.")?
        .to_string();

    #[cfg(target_os = "linux")]
    let platform_hooks = r#"FwMark = 51820
PreUp = nft delete table inet nvpn_killswitch 2>/dev/null || true
PreUp = nft add table inet nvpn_killswitch
PreUp = nft add chain inet nvpn_killswitch output '{' type filter hook output priority 0 ';' policy drop ';' '}'
PreUp = nft add rule inet nvpn_killswitch output oifname "lo" accept
PreUp = nft add rule inet nvpn_killswitch output meta mark 51820 accept
PostUp = nft add rule inet nvpn_killswitch output oifname "nvpn0" accept
PostDown = nft delete table inet nvpn_killswitch
"#;
    #[cfg(not(target_os = "linux"))]
    let platform_hooks = "";

    let config = format!(
        "[Interface]\nPrivateKey = {private_key}\nAddress = {}, {}\nDNS = {}\nMTU = {}\n{}\n[Peer]\nPublicKey = {}\nPresharedKey = {}\nAllowedIPs = 0.0.0.0/0, ::/0\nEndpoint = {}\nPersistentKeepalive = 25\n",
        profile.client_address, profile.client_ipv6_address, profile.dns, profile.mtu, platform_hooks, profile.server_public_key, profile.preshared_key, resolved_endpoint
    );
    let path = config_path(&app)?;
    write_private_file(&path, &config)?;
    // Location is intentionally kept separate from the secret WireGuard file.
    write_private_file(&app_directory(&app)?.join("location.txt"), location)?;
    Ok(location.to_string())
}

#[tauri::command]
fn get_device_key_info(app: tauri::AppHandle) -> Result<Option<DeviceKeyInfo>, String> {
    let path = private_key_path(&app)?;
    if !path.is_file() { return Ok(None); }
    let private_key = read_private_key(&app)?;
    let wg = wg_binary()?;
    let mut child = Command::new(&wg).arg("pubkey").stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::piped())
        .spawn().map_err(|e| format!("Could not read the device public key: {e}"))?;
    child.stdin.take().ok_or("Could not verify the saved device key.")?.write_all(private_key.as_bytes())
        .map_err(|e| format!("Could not verify the saved device key: {e}"))?;
    let result = child.wait_with_output().map_err(|e| format!("Could not verify the saved device key: {e}"))?;
    if !result.status.success() { return Err("The saved device key could not be verified.".into()); }
    let public_key = String::from_utf8(result.stdout).map_err(|_| "Invalid device public key.".to_string())?.trim().to_string();
    validate_wireguard_key(&public_key, "device public key")?;
    let digest = sha256_digest(public_key.as_bytes());
    let fingerprint = digest.iter().take(12).map(|b| format!("{b:02x}")).collect::<Vec<_>>().join(":");
    Ok(Some(DeviceKeyInfo { public_key, fingerprint: format!("SHA256:{fingerprint}") }))
}

#[tauri::command]
fn wipe_device_profile(app: tauri::AppHandle) -> Result<(), String> {
    if tunnel_interface_exists() { return Err("Disconnect the tunnel before wiping this device identity.".into()); }
    let dir = app_directory(&app)?;
    for name in ["device.key", "nvpn0.conf", "location.txt"] {
        let path = dir.join(name);
        if path.exists() { fs::remove_file(path).map_err(|e| format!("Could not wipe local tunnel data: {e}"))?; }
    }
    Ok(())
}
fn tunnel_interface_exists() -> bool {
    #[cfg(target_os = "windows")]
    {
        let output = Command::new("sc.exe").args(["query", "WireGuardTunnel$nvpn0"]).output();
        return output.map(|o| o.status.success() && String::from_utf8_lossy(&o.stdout).contains("RUNNING")).unwrap_or(false);
    }
    #[cfg(not(target_os = "windows"))]
    {
        let Ok(wg) = wg_binary() else { return false; };
        let output = Command::new(wg).args(["show", "nvpn0"]).output();
        output.map(|o| o.status.success()).unwrap_or(false)
    }
}

fn location_label(app: &tauri::AppHandle) -> Option<String> {
    fs::read_to_string(app_directory(app).ok()?.join("location.txt")).ok().map(|s| s.trim().to_string())
}

#[tauri::command]
fn get_tunnel_status(app: tauri::AppHandle) -> TunnelStatus {
    let connected = tunnel_interface_exists();
    let imported = config_path(&app).map(|path| path.is_file()).unwrap_or(false);
    TunnelStatus {
        connected,
        profile_imported: imported,
        location: if imported { location_label(&app) } else { None },
        message: if connected { "Native WireGuard interface is running. Verify the remote Exit route before relying on it.".into() } else { "Disconnected".into() },
    }
}

#[cfg(target_os = "windows")]
fn connect_native(path: &Path) -> Result<(), String> {
    let wireguard = wireguard_binary()?;
    let path_text = path.to_str().ok_or("Invalid tunnel path.")?;
    let quoted_path = format!("\\\"{}\\\"", path_text.replace('"', "\\\\""));
    run_windows_elevated(
        &wireguard,
        &["/installtunnelservice", &quoted_path],
        "WireGuard tunnel installation"
    )
}

#[cfg(target_os = "windows")]
fn disconnect_native(_path: &Path) -> Result<(), String> {
    let wireguard = wireguard_binary()?;
    run_windows_elevated(
        &wireguard,
        &["/uninstalltunnelservice", "nvpn0"],
        "WireGuard tunnel removal"
    )
}

#[cfg(target_os = "linux")]
fn run_privileged(program: &Path, args: &[&str], action: &str) -> Result<(), String> {
    let output = Command::new("pkexec").arg(program).args(args).output()
        .map_err(|e| format!("Could not start the privileged {action} helper (pkexec): {e}"))?;
    if !output.status.success() {
        let detail = String::from_utf8_lossy(&output.stderr).trim().chars().take(220).collect::<String>();
        return Err(if detail.is_empty() { format!("{action} was cancelled or denied by the system.") } else { format!("{action} failed: {detail}") });
    }
    Ok(())
}

#[cfg(target_os = "linux")]
fn connect_native(path: &Path) -> Result<(), String> {
    let tool = ["/usr/bin/wg-quick", "/usr/sbin/wg-quick", "/bin/wg-quick"].iter().map(PathBuf::from).find(|p| p.is_file())
        .ok_or("Install wireguard-tools before connecting.")?;
    run_privileged(&tool, &["up", path.to_str().ok_or("Invalid tunnel path.")?], "WireGuard connection")
}

#[cfg(target_os = "linux")]
fn disconnect_native(path: &Path) -> Result<(), String> {
    let tool = ["/usr/bin/wg-quick", "/usr/sbin/wg-quick", "/bin/wg-quick"].iter().map(PathBuf::from).find(|p| p.is_file())
        .ok_or("Install wireguard-tools before disconnecting.")?;
    run_privileged(&tool, &["down", path.to_str().ok_or("Invalid tunnel path.")?], "WireGuard disconnection")
}

#[cfg(target_os = "macos")]
fn run_admin_script(command: &str, action: &str) -> Result<(), String> {
    let escaped = command.replace('\\', "\\\\").replace('"', "\\\"");
    let script = format!("do shell script \"{escaped}\" with administrator privileges");
    let output = Command::new("osascript").args(["-e", &script]).output()
        .map_err(|e| format!("Could not request macOS administrator permission for {action}: {e}"))?;
    if !output.status.success() {
        let detail = String::from_utf8_lossy(&output.stderr).trim().chars().take(220).collect::<String>();
        return Err(if detail.is_empty() { format!("{action} was cancelled or denied.") } else { format!("{action} failed: {detail}") });
    }
    Ok(())
}

#[cfg(target_os = "macos")]
fn shell_quote(value: &str) -> String {
    format!("'{}'", value.replace("'", "'\\''"))
}

#[cfg(target_os = "macos")]
fn wg_quick_binary() -> Result<PathBuf, String> {
    ["/opt/homebrew/bin/wg-quick", "/usr/local/bin/wg-quick", "/usr/bin/wg-quick"].iter().map(PathBuf::from).find(|p| p.is_file())
        .ok_or("Install official WireGuard tools (wg-quick) before connecting.".into())
}

#[cfg(target_os = "macos")]
fn connect_native(_path: &Path) -> Result<(), String> {
    Err("Use the N-VPN macOS Network Extension app for native VPN connections. The Tauri desktop shell does not manage macOS routes.".into())
}

#[cfg(target_os = "macos")]
fn disconnect_native(_path: &Path) -> Result<(), String> {
    Err("Disconnect the tunnel from the N-VPN macOS Network Extension app.".into())
}

#[cfg(not(any(target_os = "windows", target_os = "linux", target_os = "macos")))]
fn connect_native(_path: &Path) -> Result<(), String> {
    Err("This build requires the native Network Extension client for this platform.".into())
}

#[cfg(not(any(target_os = "windows", target_os = "linux", target_os = "macos")))]
fn disconnect_native(_path: &Path) -> Result<(), String> {
    Err("This build requires the native Network Extension client for this platform.".into())
}

#[tauri::command]
fn connect_tunnel(app: tauri::AppHandle) -> Result<TunnelStatus, String> {
    if tunnel_interface_exists() { return Ok(get_tunnel_status(app)); }
    let path = config_path(&app)?;
    if !path.is_file() { return Err("Import a valid N-VPN enrollment profile in Settings before connecting.".into()); }
    connect_native(&path)?;
    Ok(get_tunnel_status(app))
}

#[tauri::command]
fn disconnect_tunnel(app: tauri::AppHandle) -> Result<TunnelStatus, String> {
    if !tunnel_interface_exists() { return Ok(get_tunnel_status(app)); }
    let path = config_path(&app)?;
    disconnect_native(&path)?;
    Ok(get_tunnel_status(app))
}

pub fn run() {
    tauri::Builder::default()
        .invoke_handler(tauri::generate_handler![
            generate_device_key,
            get_device_key_info,
            wipe_device_profile,
            import_enrollment_profile,
            get_tunnel_status,
            connect_tunnel,
            disconnect_tunnel
        ])
        .run(tauri::generate_context!())
        .expect("failed to start N-VPN desktop client");
}
