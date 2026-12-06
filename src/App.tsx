import { ArrowRight, MapPin, Settings2, Shield } from 'lucide-react';
import { invoke } from '@tauri-apps/api/core';
import { disable as disableAutoStart, enable as enableAutoStart, isEnabled as isAutoStartEnabled } from '@tauri-apps/plugin-autostart';
import { useEffect, useState } from 'react';
import { SettingsView } from './components/SettingsView';

type Screen = 'tunnel' | 'settings';
type DeviceKeyInfo = { publicKey: string; fingerprint: string };
type TunnelStatus = {
  connected: boolean;
  profileImported: boolean;
  location: string | null;
  message: string;
};

declare global {
  interface Window {
    __TAURI_INTERNALS__?: unknown;
  }
}

const isDesktopShell = () => typeof window !== 'undefined' && Boolean(window.__TAURI_INTERNALS__);

export default function App() {
  const [screen, setScreen] = useState<Screen>('tunnel');
  const [darkMode, setDarkMode] = useState(true);
  const [profileJson, setProfileJson] = useState('');
  const [keyInfo, setKeyInfo] = useState<DeviceKeyInfo | null>(null);
  const [profileImported, setProfileImported] = useState(false);
  const [connected, setConnected] = useState(false);
  const [location, setLocation] = useState<string | null>(null);
  const [message, setMessage] = useState('');
  const [busy, setBusy] = useState(false);
  const [keyError, setKeyError] = useState<string | null>(null);
  const [autoConnectEnabled, setAutoConnectEnabled] = useState(false);
  const [autoConnectBusy, setAutoConnectBusy] = useState(false);
  const [autoConnectError, setAutoConnectError] = useState<string | null>(null);

  useEffect(() => {
    document.documentElement.classList.toggle('dark', darkMode);
  }, [darkMode]);

  useEffect(() => {
    if (!isDesktopShell()) return;
    let cancelled = false;
    Promise.all([
      invoke<TunnelStatus>('get_tunnel_status'),
      invoke<DeviceKeyInfo | null>('get_device_key_info'),
      invoke<boolean>('get_auto_connect'),
      isAutoStartEnabled(),
    ]).then(async ([status, savedKey, serviceAuto, appAuto]) => {
      if (cancelled) return;
      setConnected(status.connected);
      setProfileImported(status.profileImported);
      setLocation(status.location);
      setMessage(status.message);
      setKeyInfo(savedKey);
      setAutoConnectEnabled(serviceAuto);
      // Keep the desktop app and the OS tunnel service in sync at sign-in.
      if (serviceAuto && !appAuto) await enableAutoStart();
      if (!serviceAuto && appAuto) await disableAutoStart();
    }).catch((error: unknown) => {
      if (!cancelled) setMessage(error instanceof Error ? error.message : 'Could not read the native VPN state.');
    });
    return () => { cancelled = true; };
  }, []);

  const generateKey = async () => {
    if (!isDesktopShell()) {
      setKeyError('Device keys can only be generated inside the installed N-VPN desktop app.');
      return;
    }
    setBusy(true);
    setKeyError(null);
    try {
      const generated = await invoke<DeviceKeyInfo>('generate_device_key');
      setKeyInfo(generated);
    } catch (error) {
      setKeyError(error instanceof Error ? error.message : 'WireGuard key generation failed.');
    } finally {
      setBusy(false);
    }
  };

  const importProfile = async () => {
    if (!isDesktopShell()) {
      setMessage('Install the N-VPN desktop app to import and activate a native tunnel profile.');
      return;
    }
    setBusy(true);
    setMessage('');
    try {
      const selectedLocation = await invoke<string>('import_enrollment_profile', { profileJson });
      setLocation(selectedLocation);
      setProfileImported(true);
      setProfileJson('');
      setMessage('Encrypted tunnel profile imported on this device.');
    } catch (error) {
      setMessage(error instanceof Error ? error.message : 'The enrollment profile could not be imported.');
    } finally {
      setBusy(false);
    }
  };

  const toggleConnection = async () => {
    if (!isDesktopShell()) {
      setMessage('A browser preview cannot create a device VPN tunnel. Use the installed native N-VPN app.');
      return;
    }
    if (!connected && !profileImported) {
      setScreen('settings');
      setMessage('Create a device key and import the operator-issued enrollment profile first.');
      return;
    }
    setBusy(true);
    setMessage('');
    try {
      if (connected && autoConnectEnabled) {
        await disableAutoStart();
        try {
          await invoke<boolean>('set_auto_connect', { enabled: false });
        } catch (error) {
          await enableAutoStart();
          throw error;
        }
        setAutoConnectEnabled(false);
      }
      const status = await invoke<TunnelStatus>(connected ? 'disconnect_tunnel' : 'connect_tunnel');
      setConnected(status.connected);
      setProfileImported(status.profileImported);
      setLocation(status.location ?? location);
      setMessage(status.message);
    } catch (error) {
      setMessage(error instanceof Error ? error.message : 'The native WireGuard operation failed.');
    } finally {
      setBusy(false);
    }
  };

  const toggleAutoConnect = async (enabled: boolean) => {
    if (!isDesktopShell()) return;
    if (enabled && !profileImported) {
      setAutoConnectError('Import an operator-issued VPN profile before enabling Auto-connect.');
      return;
    }
    setAutoConnectBusy(true);
    setAutoConnectError(null);
    try {
      if (enabled) {
        await invoke<boolean>('set_auto_connect', { enabled: true });
        try {
          await enableAutoStart();
        } catch (error) {
          await invoke<boolean>('set_auto_connect', { enabled: false });
          throw error;
        }
        setAutoConnectEnabled(true);
        const status = await invoke<TunnelStatus>('get_tunnel_status');
        setConnected(status.connected);
        setMessage('Auto-connect is enabled. The OS tunnel service will start with the computer, and the kill switch remains active when the app window is closed.');
      } else {
        // Disable the GUI launch first. If the OS tunnel service refuses the
        // change, restore the GUI launch so the two startup controls stay aligned.
        await disableAutoStart();
        try {
          await invoke<boolean>('set_auto_connect', { enabled: false });
        } catch (error) {
          await enableAutoStart();
          throw error;
        }
        setAutoConnectEnabled(false);
        setMessage('Auto-connect is off. The current VPN tunnel stays connected until you press Disconnect.');
      }
    } catch (error) {
      setAutoConnectError(error instanceof Error ? error.message : 'Could not update the OS auto-connect settings.');
      try {
        setAutoConnectEnabled(await invoke<boolean>('get_auto_connect'));
      } catch {
        // Keep the last verified state if the OS status cannot be read.
      }
    } finally {
      setAutoConnectBusy(false);
    }
  };

  const wipeDevice = async () => {
    if (!isDesktopShell()) return;
    setBusy(true);
    try {
      await invoke('wipe_device_profile');
      setKeyInfo(null);
      setProfileImported(false);
      setLocation(null);
      setMessage('Local device key and tunnel profile were removed. Ask the operator to revoke the old server peer.');
    } catch (error) {
      setMessage(error instanceof Error ? error.message : 'The device profile could not be wiped.');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#F5F7FA] text-slate-900 transition-colors dark:bg-[#090E17] dark:text-slate-100">
      <header className="sticky top-0 z-20 border-b border-slate-200/80 bg-white/90 backdrop-blur-xl dark:border-slate-800 dark:bg-[#0B1220]/90">
        <div className="mx-auto flex h-16 max-w-4xl items-center justify-between px-5 sm:px-8">
          <button type="button" onClick={() => setScreen('tunnel')} className="flex items-center gap-2.5 rounded-lg text-left">
            <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-emerald-600 text-white shadow-sm">
              <Shield className="h-5 w-5" />
            </span>
            <span className="text-lg font-bold tracking-tight">N-VPN</span>
          </button>
          <button
            type="button"
            onClick={() => setScreen(screen === 'settings' ? 'tunnel' : 'settings')}
            className={`inline-flex items-center gap-2 rounded-xl px-4 py-2.5 text-sm font-semibold transition-colors ${screen === 'settings' ? 'bg-slate-900 text-white dark:bg-slate-100 dark:text-slate-950' : 'bg-slate-100 text-slate-700 hover:bg-slate-200 dark:bg-slate-900 dark:text-slate-300 dark:hover:bg-slate-800'}`}
          >
            <Settings2 className="h-4 w-4" />
            {screen === 'settings' ? 'Tunnel' : 'Settings'}
          </button>
        </div>
      </header>

      <main className="mx-auto w-full max-w-4xl px-5 py-10 sm:px-8">
        {screen === 'tunnel' ? (
          <section className="mx-auto max-w-2xl">
            <div className="mb-8 text-center">
              <div className="mb-3 inline-flex items-center gap-2 rounded-full border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-600 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300">
                <span className={`h-2 w-2 rounded-full ${connected ? 'bg-emerald-500' : 'bg-slate-400'}`} />
                {connected ? 'Connected' : 'Not connected'}
              </div>
              <h1 className="text-3xl font-bold tracking-tight sm:text-4xl">N-VPN connection</h1>
              <p className="mt-2 text-sm text-slate-500 dark:text-slate-400">Choose your VPN location and connect.</p>
            </div>

            <div className="rounded-3xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900 sm:p-7">
              <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
                <button
                  type="button"
                  onClick={() => setScreen('settings')}
                  className="flex min-h-[78px] min-w-0 flex-1 items-center gap-4 rounded-2xl border border-slate-200 bg-slate-50 px-4 py-4 text-left transition-colors hover:border-emerald-500 dark:border-slate-700 dark:bg-slate-800/70"
                >
                  <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-white text-emerald-700 shadow-xs dark:bg-slate-700 dark:text-emerald-300">
                    <MapPin className="h-5 w-5" />
                  </span>
                  <span className="min-w-0 flex-1">
                    <span className="block text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">VPN location</span>
                    <span className="mt-1 block truncate text-base font-bold">{profileImported ? location || 'Assigned gateway' : 'Choose a deployed location'}</span>
                  </span>
                  <ArrowRight className="h-4 w-4 shrink-0 text-slate-400" />
                </button>

                <button
                  type="button"
                  onClick={toggleConnection}
                  disabled={busy}
                  className={`inline-flex min-h-[78px] min-w-[160px] items-center justify-center gap-2 rounded-2xl px-7 py-4 text-base font-bold shadow-sm transition-colors disabled:cursor-wait disabled:opacity-60 ${connected ? 'bg-slate-900 text-white hover:bg-slate-800 dark:bg-slate-100 dark:text-slate-950' : 'bg-emerald-600 text-white hover:bg-emerald-700'}`}
                >
                  <Shield className="h-5 w-5" />
                  {busy ? 'Please wait…' : connected ? 'Disconnect' : 'Connect'}
                </button>
              </div>

              {(message || (!profileImported && !connected)) && (
                <div role="status" className="mt-5 rounded-xl border border-slate-200 bg-slate-50 px-4 py-3 text-sm leading-6 text-slate-600 dark:border-slate-800 dark:bg-slate-800/60 dark:text-slate-300">
                  {message || 'No gateway profile is installed yet. Open Settings to create a device key and import the operator-issued profile.'}
                </div>
              )}
            </div>
          </section>
        ) : (
          <SettingsView
            darkMode={darkMode}
            onToggleDarkMode={() => setDarkMode(value => !value)}
            autoConnectEnabled={autoConnectEnabled}
            autoConnectBusy={autoConnectBusy}
            autoConnectError={autoConnectError}
            onToggleAutoConnect={toggleAutoConnect}
            profileJson={profileJson}
            onProfileJsonChange={setProfileJson}
            profileImported={profileImported}
            location={location}
            keyInfo={keyInfo}
            keyError={keyError}
            busy={busy}
            onGenerateKey={generateKey}
            onImportProfile={importProfile}
            onWipeDevice={wipeDevice}
          />
        )}
      </main>

      <footer className="mx-auto flex max-w-4xl items-center justify-between px-5 pb-7 text-xs text-slate-400 sm:px-8">
        <span>N-VPN</span>
        <span>Developer: N Tech</span>
      </footer>
    </div>
  );
}
