; Install the pinned Radiance daemon as the N-VPN Windows service.
; The service executable path follows the selected per-machine install folder.
!macro NSIS_HOOK_POSTINSTALL
  System::Call 'kernel32::SetEnvironmentVariableW(w "NVPN_SERVICE_BIN", w "$INSTDIR\NVpnSvc.exe") i .r0'
  nsExec::ExecToLog '"$INSTDIR\resources\nvpnd.exe" install --data-path "$COMMONAPPDATA\N-VPN" --log-path "$COMMONAPPDATA\N-VPN\Logs"'
  Pop $0
  System::Call 'kernel32::SetEnvironmentVariableW(w "NVPN_SERVICE_BIN", w "") i .r0'
  StrCmp $0 "0" nvpn_service_install_ok
  MessageBox MB_ICONSTOP|MB_OK "N-VPN could not install its VPN service. Run the installer as Administrator, then repair the installation."
  Abort
  nvpn_service_install_ok:
!macroend
!macro NSIS_HOOK_PREUNINSTALL
  IfFileExists "$INSTDIR\resources\nvpnd.exe" 0 nvpn_uninstall_done
  System::Call 'kernel32::SetEnvironmentVariableW(w "NVPN_SERVICE_BIN", w "$INSTDIR\NVpnSvc.exe") i .r0'
  nsExec::ExecToLog '"$INSTDIR\resources\nvpnd.exe" uninstall'
  Pop $0
  System::Call 'kernel32::SetEnvironmentVariableW(w "NVPN_SERVICE_BIN", w "") i .r0'
  nvpn_uninstall_done:
!macroend