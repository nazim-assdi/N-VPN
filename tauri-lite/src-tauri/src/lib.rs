use serde_json::{json, Value};
use std::{io::Write, process::{Command, Stdio}};
use tauri::{AppHandle, Manager};
use tauri_plugin_opener::OpenerExt;

#[cfg(target_os = "windows")]
fn invoke_bridge_blocking(app: AppHandle, operation: &'static str, payload: Value) -> Result<Value, String> {
    let resources = app.path().resource_dir().map_err(|e| format!("Cannot resolve N-VPN resources: {e}"))?;
    let executable = resources.join("nvpnctl.exe");
    if !executable.is_file() { return Err(format!("Missing engine bridge: {}", executable.display())); }
    let mut command = Command::new(&executable);
    command.arg(operation).stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::piped());
    #[cfg(target_os = "windows")]
    { use std::os::windows::process::CommandExt; command.creation_flags(0x08000000); }
    let mut child = command.spawn().map_err(|e| format!("Cannot start N-VPN engine bridge: {e}"))?;
    let request = serde_json::to_vec(&payload).map_err(|e| e.to_string())?;
    let mut input = child.stdin.take().ok_or("Engine input pipe unavailable")?;
    input.write_all(&request).map_err(|e| e.to_string())?;
    drop(input);
    let output = child.wait_with_output().map_err(|e| e.to_string())?;
    if !output.status.success() {
        let detail = String::from_utf8_lossy(&output.stderr).trim().to_string();
        return Err(if detail.is_empty() { format!("Engine bridge exited with {}", output.status) } else { detail });
    }
    serde_json::from_slice(&output.stdout).map_err(|e| format!("Invalid engine response: {e}"))
}
#[cfg(not(target_os = "windows"))]
fn invoke_bridge_blocking(_app: AppHandle, _operation: &'static str, _payload: Value) -> Result<Value, String> {
    Err("Android VpnService bridge is not part of this Windows build.".into())
}
async fn bridge(app: AppHandle, operation: &'static str, payload: Value) -> Result<Value, String> {
    tauri::async_runtime::spawn_blocking(move || invoke_bridge_blocking(app, operation, payload))
        .await.map_err(|e| e.to_string())?
}
#[tauri::command]
async fn vpn_status(app: AppHandle) -> Result<Value, String> { bridge(app, "status", json!({})).await }
#[tauri::command]
async fn list_servers(app: AppHandle) -> Result<Value, String> { bridge(app, "servers", json!({})).await }
#[tauri::command]
async fn connect_vpn(app: AppHandle, tag: String) -> Result<Value, String> {
    let tag = if tag.trim().is_empty() { "auto".to_string() } else { tag.trim().to_string() };
    bridge(app, "connect", json!({"tag":tag})).await
}
#[tauri::command]
async fn disconnect_vpn(app: AppHandle) -> Result<Value, String> { bridge(app, "disconnect", json!({})).await }
#[tauri::command]
async fn add_servers(app: AppHandle, urls: Vec<String>) -> Result<Value, String> {
    if urls.is_empty() || urls.len() > 100 { return Err("Add between 1 and 100 links.".into()); }
    bridge(app, "add-urls", json!({"urls":urls})).await
}
#[tauri::command]
async fn remove_server(app: AppHandle, tag: String) -> Result<Value, String> {
    if tag.trim().is_empty() { return Err("Server tag is required.".into()); }
    bridge(app, "remove", json!({"tags":[tag.trim()]})).await
}
#[tauri::command]
async fn open_provider(app: AppHandle, provider: String) -> Result<(), String> {
    let url = match provider.as_str() {
        "proton" => "https://protonvpn.com/free-vpn",
        "windscribe" => "https://windscribe.com/features/use-for-free",
        "privado" => "https://www.privadovpn.com/freevpn/",
        "hideme" => "https://hide.me/en/free-vpn",
        _ => return Err("Unknown VPN provider.".into()),
    };
    app.opener().open_url(url, None::<&str>).map_err(|e| e.to_string())
}
#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        .plugin(tauri_plugin_opener::init())
        .invoke_handler(tauri::generate_handler![vpn_status,list_servers,connect_vpn,disconnect_vpn,add_servers,remove_server,open_provider])
        .run(tauri::generate_context!()).expect("error while running N-VPN Lite");
}