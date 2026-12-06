import { ArrowRight, Check, Laptop, MapPin, Moon, Settings2, Shield, Sun } from 'lucide-react';
import { useEffect, useMemo, useState } from 'react';
import { SettingsView } from './components/SettingsView';
import { generateClientKeyMaterial, type KeyMaterial } from './core/crypto';
import { DEPLOYMENT_STATUS } from './core/deploymentStatus';

type Screen = 'tunnel' | 'settings';

const EMPTY_KEYS: KeyMaterial = {
  privateKey: '',
  publicKey: '',
  preSharedKey: '',
  keyFingerprint: 'Generating device key…',
  generatedAtIso: '',
  algorithm: 'X25519 + WireGuard PSK',
};

function detectDeviceOs(): string {
  const ua = navigator.userAgent.toLowerCase();
  if (/iphone|ipad|ipod/.test(ua)) return 'iOS';
  if (/android/.test(ua)) return 'Android';
  if (/macintosh|mac os x/.test(ua)) return 'macOS';
  if (/windows/.test(ua)) return 'Windows';
  if (/linux/.test(ua)) return 'Linux';
  return 'This device';
}

export default function App() {
  const [screen, setScreen] = useState<Screen>('tunnel');
  const [darkMode, setDarkMode] = useState(true);
  const [deviceKeys, setDeviceKeys] = useState<KeyMaterial>(EMPTY_KEYS);
  const [keyError, setKeyError] = useState<string | null>(null);
  const [rotatingKeys, setRotatingKeys] = useState(false);
  const deviceOs = useMemo(detectDeviceOs, []);

  useEffect(() => {
    document.documentElement.classList.toggle('dark', darkMode);
  }, [darkMode]);

  const rotateKeys = async () => {
    setRotatingKeys(true);
    try {
      const freshKeys = await generateClientKeyMaterial();
      setDeviceKeys(freshKeys);
      setKeyError(null);
    } catch (error) {
      setKeyError(error instanceof Error ? error.message : 'Device key generation failed.');
    } finally {
      setRotatingKeys(false);
    }
  };

  useEffect(() => {
    let cancelled = false;
    generateClientKeyMaterial()
      .then((freshKeys) => {
        if (!cancelled) {
          setDeviceKeys(freshKeys);
          setKeyError(null);
        }
      })
      .catch((error: unknown) => {
        if (!cancelled) setKeyError(error instanceof Error ? error.message : 'Device key generation failed.');
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const backendReady = DEPLOYMENT_STATUS.vpnBackendConfigured;

  return (
    <div className="min-h-screen bg-[#F5F7FA] text-slate-900 transition-colors dark:bg-[#090E17] dark:text-slate-100">
      <header className="sticky top-0 z-20 border-b border-slate-200/80 bg-white/90 backdrop-blur-xl dark:border-slate-800 dark:bg-[#0B1220]/90">
        <div className="mx-auto flex h-16 max-w-5xl items-center justify-between px-5 sm:px-8">
          <button type="button" onClick={() => setScreen('tunnel')} className="flex items-center gap-2.5 rounded-lg text-left">
            <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-emerald-600 text-white shadow-sm">
              <Shield className="h-5 w-5" />
            </span>
            <span className="text-lg font-bold tracking-tight">N-VPN</span>
          </button>

          <nav className="flex items-center gap-1 rounded-xl bg-slate-100 p-1 dark:bg-slate-900">
            <button
              type="button"
              aria-current={screen === 'tunnel' ? 'page' : undefined}
              onClick={() => setScreen('tunnel')}
              className={`rounded-lg px-4 py-2 text-sm font-semibold transition-colors ${screen === 'tunnel' ? 'bg-white text-slate-900 shadow-xs dark:bg-slate-700 dark:text-white' : 'text-slate-500 hover:text-slate-900 dark:text-slate-400 dark:hover:text-white'}`}
            >
              Tunnel
            </button>
            <button
              type="button"
              aria-current={screen === 'settings' ? 'page' : undefined}
              onClick={() => setScreen('settings')}
              className={`inline-flex items-center gap-2 rounded-lg px-4 py-2 text-sm font-semibold transition-colors ${screen === 'settings' ? 'bg-white text-slate-900 shadow-xs dark:bg-slate-700 dark:text-white' : 'text-slate-500 hover:text-slate-900 dark:text-slate-400 dark:hover:text-white'}`}
            >
              <Settings2 className="h-4 w-4" />
              Settings
            </button>
          </nav>
        </div>
      </header>

      <main className="mx-auto w-full max-w-5xl px-5 py-10 sm:px-8">
        {screen === 'tunnel' ? (
          <section className="mx-auto max-w-2xl">
            <div className="mb-8 text-center">
              <div className="mb-3 inline-flex items-center gap-2 rounded-full border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-600 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300">
                <span className="h-2 w-2 rounded-full bg-slate-400" />
                Not connected
              </div>
              <h1 className="text-3xl font-bold tracking-tight sm:text-4xl">Your VPN connection</h1>
              <p className="mt-2 text-sm text-slate-500 dark:text-slate-400">Choose a location and connect your device.</p>
            </div>

            <div className="rounded-3xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900 sm:p-7">
              <div className="grid grid-cols-[1fr_auto_1fr] items-center gap-3 sm:gap-5">
                <div className="min-w-0 rounded-2xl border border-slate-200 bg-slate-50 p-4 dark:border-slate-700 dark:bg-slate-800/70 sm:p-5">
                  <div className="mb-4 flex h-10 w-10 items-center justify-center rounded-xl bg-white text-slate-700 shadow-xs dark:bg-slate-700 dark:text-slate-100">
                    <Laptop className="h-5 w-5" />
                  </div>
                  <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">This device</p>
                  <p className="mt-1 truncate text-base font-bold sm:text-lg">{deviceOs}</p>
                </div>

                <div className="flex h-9 w-9 items-center justify-center rounded-full border border-slate-200 bg-white text-slate-400 dark:border-slate-700 dark:bg-slate-900">
                  <ArrowRight className="h-4 w-4" />
                </div>

                <button
                  type="button"
                  onClick={() => setScreen('settings')}
                  className="min-w-0 rounded-2xl border border-dashed border-slate-300 bg-slate-50 p-4 text-left transition-colors hover:border-emerald-500 dark:border-slate-700 dark:bg-slate-800/70 sm:p-5"
                >
                  <div className="mb-4 flex h-10 w-10 items-center justify-center rounded-xl bg-white text-emerald-700 shadow-xs dark:bg-slate-700 dark:text-emerald-300">
                    <MapPin className="h-5 w-5" />
                  </div>
                  <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">VPN location</p>
                  <p className="mt-1 truncate text-base font-bold sm:text-lg">Choose in Settings</p>
                </button>
              </div>

              <button
                type="button"
                disabled={!backendReady}
                aria-disabled={!backendReady}
                title={!backendReady ? 'Connect is locked until a real VPN service and gateway are configured.' : 'Connect to N-VPN'}
                className="mt-7 inline-flex min-h-14 w-full items-center justify-center gap-2 rounded-2xl bg-emerald-600 px-6 py-4 text-base font-bold text-white shadow-sm transition-colors hover:bg-emerald-700 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-emerald-600 disabled:cursor-not-allowed disabled:bg-slate-300 disabled:text-slate-600 disabled:shadow-none dark:disabled:bg-slate-700 dark:disabled:text-slate-400"
              >
                <Shield className="h-5 w-5" />
                Connect
              </button>

              {!backendReady && (
                <p className="mt-3 text-center text-xs text-slate-500 dark:text-slate-400">
                  Connect will be enabled when a real VPN gateway and tunnel service are configured.
                </p>
              )}
            </div>
          </section>
        ) : (
          <SettingsView
            darkMode={darkMode}
            onToggleDarkMode={() => setDarkMode((value) => !value)}
            deviceOs={deviceOs}
            keys={deviceKeys}
            keyError={keyError}
            rotatingKeys={rotatingKeys}
            onRotateKeys={rotateKeys}
          />
        )}
      </main>

      <footer className="mx-auto flex max-w-5xl items-center justify-between px-5 pb-7 text-xs text-slate-400 sm:px-8">
        <span>N-VPN</span>
        <span>Developer: N Tech</span>
      </footer>
    </div>
  );
}
