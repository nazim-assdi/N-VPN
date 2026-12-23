; Install the pinned Radiance daemon as the N-VPN Windows service.
; This hook runs from the per-machine NSIS installer (RequestExecutionLevel admin).
; Use NSIS's documented COMMONPROGRAMDATA variable for the shared service data.
!macro NSIS_HOOK_POSTINSTALL
  DetailPrint "Preparing N-VPN service data directory..."
  CreateDirectory "$COMMONPROGRAMDATA\\N-VPN\\Logs"

  IfFileExists "$INSTDIR\\resources\\nvpnd.exe" nvpn_daemon_found
  MessageBox MB_ICONSTOP|MB_OK "N-VPN engine file is missing: $INSTDIR\\resources\\nvpnd.exe"
  Abort
  nvpn_daemon_found:

  DetailPrint "Installing N-VPN Windows service..."
  System::Call 'kernel32::SetEnvironmentVariableW(w "NVPN_SERVICE_BIN", w "$INSTDIR\\NVpnSvc.exe") i .r0'
  nsExec::ExecToLog /TIMEOUT=120000 '"$INSTDIR\\resources\\nvpnd.exe" install --data-path "$COMMONPROGRAMDATA\\N-VPN" --log-path "$COMMONPROGRAMDATA\\N-VPN\\Logs"'
  Pop $0
  System::Call 'kernel32::SetEnvironmentVariableW(w "NVPN_SERVICE_BIN", w "") i .r0'

  StrCmp $0 "0" nvpn_service_install_ok
  DetailPrint "N-VPN service installation failed with result: $0"
  MessageBox MB_ICONSTOP|MB_OK "N-VPN could not install its VPN service (result: $0). Run this installer with Administrator rights, then try Repair. Open Show details above for the engine log."
  Abort
  nvpn_service_install_ok:
  DetailPrint "N-VPN Windows service installed successfully."
!macroend

!macro NSIS_HOOK_PREUNINSTALL
  IfFileExists "$INSTDIR\\resources\\nvpnd.exe" 0 nvpn_uninstall_done
  DetailPrint "Removing N-VPN Windows service..."
  System::Call 'kernel32::SetEnvironmentVariableW(w "NVPN_SERVICE_BIN", w "$INSTDIR\\NVpnSvc.exe") i .r0'
  nsExec::ExecToLog /TIMEOUT=60000 '"$INSTDIR\\resources\\nvpnd.exe" uninstall'
  Pop $0
  System::Call 'kernel32::SetEnvironmentVariableW(w "NVPN_SERVICE_BIN", w "") i .r0'
  nvpn_uninstall_done:
!macroend
