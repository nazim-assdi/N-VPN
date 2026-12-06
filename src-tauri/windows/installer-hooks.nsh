!define NVPN_HOOK_DIR "${__FILEDIR__}"

!macro NSIS_HOOK_POSTINSTALL
  ; Install the signed official WireGuard runtime if it is not already present.
  ; The runtime provides wireguard.exe, the tunnel service and Wintun driver.
  IfFileExists "$PROGRAMFILES64\WireGuard\wireguard.exe" nvpn_wireguard_ready

  CreateDirectory "$TEMP\N-VPN-WireGuard"
  SetOutPath "$TEMP\N-VPN-WireGuard"
  File "${NVPN_HOOK_DIR}\wireguard-amd64-1.1.1.msi"
  ExecWait '"$SYSDIR\msiexec.exe" /i "$TEMP\N-VPN-WireGuard\wireguard-amd64-1.1.1.msi" /qn /norestart' $0
  Delete "$TEMP\N-VPN-WireGuard\wireguard-amd64-1.1.1.msi"
  RMDir "$TEMP\N-VPN-WireGuard"

  StrCmp $0 "0" nvpn_wireguard_ready
  StrCmp $0 "3010" nvpn_wireguard_ready
  MessageBox MB_ICONSTOP|MB_OK "The official WireGuard runtime could not be installed (exit code $0). N-VPN needs WireGuard for Windows before it can create a protected tunnel."
  Abort

nvpn_wireguard_ready:
!macroend
