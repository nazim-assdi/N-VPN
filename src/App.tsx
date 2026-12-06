import {
  Globe,
  Laptop,
  Lock,
  Moon,
  Network,
  Shield,
  Sun,
} from 'lucide-react';
import { useEffect, useMemo, useRef, useState } from 'react';
import { BridgesSecurityView } from './components/BridgesSecurityView';
import { CountryPickerModal } from './components/CountryPickerModal';
import { DevicesOsView } from './components/DevicesOsView';
import { LocationsView } from './components/LocationsView';
import { TunnelView } from './components/TunnelView';
import { generateClientKeyMaterial, type KeyMaterial } from './core/crypto';
import { DEPLOYMENT_STATUS } from './core/deploymentStatus';
import {
  VPN_SERVERS,
  getFastestServer,
  getOptimalDoubleHopPair,
  type VpnServer,
} from './core/servers';
import {
  BUILTIN_BRIDGES,
  deriveTunnelSummary,
  type BridgeRelay,
  type ConnectionState,
  type TunnelSettings,
} from './core/vpnEngine';

type NavTab = 'tunnel' | 'locations' | 'bridges' | 'devices';

const INITIAL_KEYS: KeyMaterial = {
  privateKey: 'cG1lWXh5b25wUXJzdHV2d3h5ejAxMjM0NTY3ODlhYmM=',
  publicKey: 'vE9kLmN2pQ5rT8wX1yB4cD7fH0jM3nP6sU9xA2eG5kQ=',
  preSharedKey: 'dW5wUXJzdHV2d3h5ejAxMjM0NTY3ODlhYmNkZWZnaGk=',
  keyFingerprint: 'SHA256:9f2c:4a18:7d3e:01b5:c48a:e912',
  generatedAtIso: '2026-12-05T00:00:00.000Z',
  algorithm: 'Curve25519 + 256-bit PQ-PSK',
};

const NAV_ITEMS: { id: NavTab; label: string; breadcrumb: string; icon: typeof Shield }[] = [
  { id: 'tunnel', label: 'Tunnel', breadcrumb: 'Tunnel / Control Center', icon: Shield },
  { id: 'locations', label: 'Locations', breadcrumb: 'Locations / Global Country Directory', icon: Globe },
  { id: 'bridges', label: 'Bridges & Security', breadcrumb: 'Bridges & Security / Firewall Bypass', icon: Network },
  { id: 'devices', label: 'Devices & OS', breadcrumb: 'Devices & OS / Integration', icon: Laptop },
];

export default function App() {
  const [activeTab, setActiveTab] = useState<NavTab>('tunnel');
  const [darkMode, setDarkMode] = useState(false);

  const [connectionState, setConnectionState] = useState<ConnectionState>('disconnected');
  const [elapsedSeconds, setElapsedSeconds] = useState(0);

  const [entryServer, setEntryServer] = useState<VpnServer>(VPN_SERVERS[0]); // Switzerland
  const [exitServer, setExitServer] = useState<VpnServer>(VPN_SERVERS[1]); // Iceland
  const [pickerMode, setPickerMode] = useState<'entry' | 'exit' | null>(null);

  const [settings, setSettings] = useState<TunnelSettings>({
    doubleEncryption: true,
    obfuscation: 'obfs4',
    cipherSuite: 'double-chacha20-aes256gcm',
    killSwitch: true,
    dnsLeakShield: true,
    ipv6Block: true,
    postQuantumPsk: true,
    splitTunnelApps: [],
  });

  const [bridges, setBridges] = useState<BridgeRelay[]>(BUILTIN_BRIDGES);
  const [activeBridgeId, setActiveBridgeId] = useState<string>(BUILTIN_BRIDGES[0].id);
  const [keys, setKeys] = useState<KeyMaterial>({
    privateKey: '',
    publicKey: '',
    preSharedKey: '',
    keyFingerprint: 'Unavailable',
    generatedAtIso: '',
    algorithm: 'Waiting for secure key generation',
  });
  const [keyError, setKeyError] = useState<string | null>(null);
  const [connectionNotice, setConnectionNotice] = useState<string | null>(
    DEPLOYMENT_STATUS.vpnBackendConfigured ? null : 'VPN connection is disabled: this repository has no deployed tunnel backend or verified server peers.',
  );
  const [isRotatingKeys, setIsRotatingKeys] = useState(false);

  const connectTimerRef = useRef<number | null>(null);

  useEffect(() => {
    document.documentElement.classList.toggle('dark', darkMode);
  }, [darkMode]);

  useEffect(() => {
    let cancelled = false;
    generateClientKeyMaterial()
      .then((fresh) => {
        if (!cancelled) {
          setKeys(fresh);
          setKeyError(null);
        }
      })
      .catch((error: unknown) => {
        if (!cancelled) {
          setKeyError(error instanceof Error ? error.message : 'Secure key generation failed.');
        }
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (connectionState !== 'connected') {
      return;
    }
    const interval = window.setInterval(() => {
      setElapsedSeconds((prev) => prev + 1);
    }, 1000);
    return () => window.clearInterval(interval);
  }, [connectionState]);

  useEffect(() => {
    return () => {
      if (connectTimerRef.current !== null) {
        window.clearTimeout(connectTimerRef.current);
      }
    };
  }, []);

  const activeBridge = useMemo(
    () => bridges.find((b) => b.id === activeBridgeId) ?? bridges[0],
    [bridges, activeBridgeId],
  );

  const summary = useMemo(
    () =>
      deriveTunnelSummary({
        entryServer,
        exitServer,
        settings,
        activeBridge,
      }),
    [entryServer, exitServer, settings, activeBridge],
  );

  const initiateConnect = () => {
    if (!DEPLOYMENT_STATUS.vpnBackendConfigured) {
      setConnectionNotice('Connection blocked: no real VPN backend is configured. The interface is a preview and cannot protect device traffic.');
      return;
    }
    setConnectionNotice('No native tunnel adapter is connected to this web client yet.');
  };

  const handleToggleConnect = () => {
    if (connectionState === 'connected') {
      if (connectTimerRef.current !== null) {
        window.clearTimeout(connectTimerRef.current);
      }
      setConnectionState('disconnected');
      setElapsedSeconds(0);
    } else if (connectionState === 'disconnected') {
      initiateConnect();
    }
  };

  const handleQuickFastest = () => {
    const requireObfs = settings.obfuscation !== 'none';
    if (settings.doubleEncryption) {
      const pair = getOptimalDoubleHopPair(VPN_SERVERS, undefined, requireObfs);
      setEntryServer(pair.entry);
      setExitServer(pair.exit);
    } else {
      const fastest = getFastestServer(VPN_SERVERS, requireObfs);
      setExitServer(fastest);
    }
    initiateConnect();
  };

  const handleUpdateSettings = (patch: Partial<TunnelSettings>) => {
    setSettings((prev) => {
      const next = { ...prev, ...patch };
      if (patch.doubleEncryption && entryServer.countryCode === exitServer.countryCode) {
        const pair = getOptimalDoubleHopPair(VPN_SERVERS, exitServer.id, next.obfuscation !== 'none');
        setEntryServer(pair.entry);
      }
      return next;
    });
  };

  const handleRotateKeys = async () => {
    setIsRotatingKeys(true);
    try {
      const fresh = await generateClientKeyMaterial();
      setKeys(fresh);
      setKeyError(null);
    } catch (error) {
      setKeyError(error instanceof Error ? error.message : 'Secure key generation failed.');
    } finally {
      setIsRotatingKeys(false);
    }
  };

  const handleWipeSession = async () => {
    if (connectTimerRef.current !== null) {
      window.clearTimeout(connectTimerRef.current);
    }
    setConnectionState('disconnected');
    setElapsedSeconds(0);
    await handleRotateKeys();
  };

  const handleSelectExitServer = (server: VpnServer) => {
    setExitServer(server);
    if (settings.doubleEncryption && server.countryCode === entryServer.countryCode) {
      const pair = getOptimalDoubleHopPair(VPN_SERVERS, server.id, settings.obfuscation !== 'none');
      setEntryServer(pair.entry);
    }
    if (connectionState === 'connected') {
      initiateConnect();
    }
  };

  const handleSelectEntryServer = (server: VpnServer) => {
    setEntryServer(server);
    if (settings.doubleEncryption && server.countryCode === exitServer.countryCode) {
      const pair = getOptimalDoubleHopPair(VPN_SERVERS, undefined, settings.obfuscation !== 'none');
      setExitServer(pair.exit.id === server.id ? pair.entry : pair.exit);
    }
  };

  const handleSwapEntryExit = () => {
    const prevEntry = entryServer;
    const prevExit = exitServer;
    setEntryServer(prevExit);
    setExitServer(prevEntry);
    if (connectionState === 'connected') {
      initiateConnect();
    }
  };

  const handleSelectPresetCountry = (code: string) => {
    const found = VPN_SERVERS.find((s) => s.countryCode === code);
    if (!found) return;
    handleSelectExitServer(found);
  };

  const handleSelectBridge = (bridge: BridgeRelay) => {
    setActiveBridgeId(bridge.id);
    setSettings((prev) => ({
      ...prev,
      obfuscation: bridge.protocol,
    }));
  };

  const handleAddCustomBridge = (bridge: BridgeRelay) => {
    setBridges((prev) => [bridge, ...prev]);
    setActiveBridgeId(bridge.id);
    setSettings((prev) => ({
      ...prev,
      obfuscation: bridge.protocol,
    }));
  };

  const handleRemoveCustomBridge = (id: string) => {
    setBridges((prev) => {
      const remaining = prev.filter((b) => b.id !== id);
      if (activeBridgeId === id && remaining.length > 0) {
        setActiveBridgeId(remaining[0].id);
      }
      return remaining;
    });
  };

  const currentNav = NAV_ITEMS.find((n) => n.id === activeTab) ?? NAV_ITEMS[0];

  return (
    <div className="flex min-h-screen bg-[#F7F8FA] text-[#0B1220] dark:bg-[#0B0F17] dark:text-[#F1F5F9]">
      {/* Desktop Sidebar */}
      <aside className="hidden w-60 shrink-0 flex-col justify-between border-r border-slate-200 bg-white p-5 lg:flex dark:border-slate-800 dark:bg-slate-900">
        <div>
          <div className="px-2 py-1">
            <a
              href="#tunnel"
              onClick={(e) => {
                e.preventDefault();
                setActiveTab('tunnel');
              }}
              className="inline-flex items-center gap-2 font-display text-lg font-bold tracking-tight text-slate-900 whitespace-nowrap dark:text-slate-50"
            >
              <svg
                width="20"
                height="20"
                viewBox="0 0 24 24"
                fill="none"
                aria-hidden="true"
                className="shrink-0 text-emerald-600 dark:text-emerald-400"
              >
                <path
                  d="M12 2.5L4 5.8V11.6C4 16.5 7.4 20.9 12 22C16.6 20.9 20 16.5 20 11.6V5.8L12 2.5Z"
                  stroke="currentColor"
                  strokeWidth="2"
                  strokeLinejoin="round"
                />
                <path
                  d="M9 11.8L11.2 14L15.3 9.8"
                  stroke="currentColor"
                  strokeWidth="2"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
              </svg>
              <span>Veyl</span>
            </a>
          </div>

          <nav aria-label="Main navigation" className="mt-6 space-y-1">
            {NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              const isActive = activeTab === item.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  aria-current={isActive ? 'page' : undefined}
                  onClick={() => setActiveTab(item.id)}
                  className={`flex min-h-[42px] w-full items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors whitespace-nowrap ${
                    isActive
                      ? 'bg-slate-900 text-white dark:bg-slate-100 dark:text-slate-950'
                      : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900 dark:text-slate-400 dark:hover:bg-slate-800 dark:hover:text-slate-100'
                  }`}
                >
                  <Icon className="h-4 w-4 shrink-0" />
                  <span>{item.label}</span>
                </button>
              );
            })}
          </nav>
        </div>

        <div className="border-t border-slate-100 pt-4 dark:border-slate-800">
          <p className="text-xs font-medium text-slate-700 dark:text-slate-300">
            {connectionState === 'connected' ? 'Tunnel Encrypted' : 'Tunnel Standby'}
          </p>
          <p className="mt-0.5 truncate text-xs text-slate-500 dark:text-slate-400">
            {settings.doubleEncryption ? 'Double-Hop' : 'Single-Hop'} · {VPN_SERVERS.length} Countries
          </p>
        </div>
      </aside>

      {/* Main Content Area */}
      <div className="flex min-w-0 flex-1 flex-col">
        {/* Top Bar */}
        <header className="sticky top-0 z-20 flex h-14 items-center justify-between gap-4 border-b border-slate-200 bg-white/95 px-4 backdrop-blur-xs sm:px-6 dark:border-slate-800 dark:bg-slate-900/95">
          <div className="flex items-center gap-3 min-w-0">
            <span className="font-display text-base font-bold tracking-tight text-slate-900 whitespace-nowrap shrink-0 lg:hidden dark:text-slate-50">
              Veyl
            </span>
            <span className="hidden truncate text-sm font-medium text-slate-600 lg:inline dark:text-slate-300">
              {currentNav.breadcrumb}
            </span>
          </div>

          <div className="flex items-center gap-2.5 shrink-0">
            <button
              type="button"
              onClick={() => setDarkMode((prev) => !prev)}
              aria-label={darkMode ? 'Switch to light theme' : 'Switch to dark theme'}
              className="inline-flex h-9 w-9 items-center justify-center rounded-lg border border-slate-200 bg-white text-slate-600 transition-colors hover:bg-slate-50 hover:text-slate-900 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300 dark:hover:bg-slate-700"
            >
              {darkMode ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>

            {activeTab !== 'tunnel' ? (
              <button
                type="button"
                onClick={handleToggleConnect}
                disabled={!DEPLOYMENT_STATUS.vpnBackendConfigured || connectionState === 'connecting'}
                className={`inline-flex min-h-[36px] items-center gap-1.5 rounded-lg px-3.5 py-1.5 text-xs font-semibold transition-colors whitespace-nowrap shrink-0 ${
                  connectionState === 'connected'
                    ? 'bg-slate-900 text-white hover:bg-slate-800 dark:bg-slate-100 dark:text-slate-950'
                    : 'bg-emerald-600 text-white hover:bg-emerald-700 dark:bg-emerald-500 dark:text-slate-950'
                }`}
              >
                <Lock className="h-3.5 w-3.5" />
                {connectionState === 'connected'
                  ? 'Disconnect'
                  : connectionState === 'connecting'
                    ? 'Connecting...'
                    : 'Quick Connect'}
              </button>
            ) : (
              <span className="text-xs font-medium text-slate-500 whitespace-nowrap shrink-0 dark:text-slate-400">
                {connectionState === 'connected' ? 'Encrypted' : 'Standby'}
              </span>
            )}
          </div>
        </header>

        {/* Mobile inline view navigation (non-sticky so mobile sticky height stays under 15%) */}
        <nav
          aria-label="Mobile view switcher"
          className="grid grid-cols-4 gap-1 border-b border-slate-200 bg-white px-3 py-2 lg:hidden dark:border-slate-800 dark:bg-slate-900"
        >
          {NAV_ITEMS.map((item) => {
            const isActive = activeTab === item.id;
            const mobileLabel =
              item.id === 'bridges' ? 'Bridges' : item.id === 'devices' ? 'Devices' : item.label;
            return (
              <button
                key={item.id}
                type="button"
                aria-current={isActive ? 'page' : undefined}
                onClick={() => setActiveTab(item.id)}
                className={`min-h-[36px] rounded-md px-2 py-1.5 text-center text-xs font-medium transition-colors whitespace-nowrap ${
                  isActive
                    ? 'bg-slate-900 text-white dark:bg-slate-100 dark:text-slate-950'
                    : 'text-slate-600 hover:bg-slate-100 dark:text-slate-400 dark:hover:bg-slate-800'
                }`}
              >
                {mobileLabel}
              </button>
            );
          })}
        </nav>

        <main className="mx-auto w-full max-w-[1160px] flex-1 px-4 py-6 sm:px-6 lg:px-8">
          {(connectionNotice || keyError) && (
            <div role="status" className="mb-5 rounded-lg border border-amber-300 bg-amber-50 px-4 py-3 text-sm text-amber-950 dark:border-amber-900/70 dark:bg-amber-950/20 dark:text-amber-100">
              {connectionNotice && <p>{connectionNotice}</p>}
              {keyError && <p className={connectionNotice ? 'mt-1' : ''}>Secure key generation: {keyError}</p>}
            </div>
          )}
          {activeTab === 'tunnel' && (
            <TunnelView
              connectionState={connectionState}
              elapsedSeconds={elapsedSeconds}
              entryServer={entryServer}
              exitServer={exitServer}
              settings={settings}
              summary={summary}
              keys={keys}
              activeBridge={activeBridge}
              isRotatingKeys={isRotatingKeys}
              onToggleConnect={handleToggleConnect}
              onQuickFastest={handleQuickFastest}
              onUpdateSettings={handleUpdateSettings}
              onRotateKeys={handleRotateKeys}
              onWipeSession={handleWipeSession}
              onSwapEntryExit={handleSwapEntryExit}
              onOpenCountryPicker={(mode) => setPickerMode(mode)}
              onSelectPresetCountry={handleSelectPresetCountry}
              onNavigate={(tab) => setActiveTab(tab)}
            />
          )}

          {activeTab === 'locations' && (
            <LocationsView
              entryServer={entryServer}
              exitServer={exitServer}
              doubleEncryption={settings.doubleEncryption}
              onSelectExitServer={handleSelectExitServer}
              onSelectEntryServer={handleSelectEntryServer}
              onToggleDoubleEncryption={(enabled) =>
                handleUpdateSettings({ doubleEncryption: enabled })
              }
            />
          )}

          {activeTab === 'bridges' && (
            <BridgesSecurityView
              settings={settings}
              bridges={bridges}
              activeBridgeId={activeBridgeId}
              onUpdateSettings={handleUpdateSettings}
              onSelectBridge={handleSelectBridge}
              onAddCustomBridge={handleAddCustomBridge}
              onRemoveCustomBridge={handleRemoveCustomBridge}
              onWipeSession={handleWipeSession}
            />
          )}

          {activeTab === 'devices' && (
            <DevicesOsView
              entryServer={entryServer}
              exitServer={exitServer}
              settings={settings}
              keys={keys}
              activeBridge={activeBridge}
              isRotatingKeys={isRotatingKeys}
              onRotateKeys={handleRotateKeys}
            />
          )}
        </main>
      </div>

      <CountryPickerModal
        open={pickerMode !== null}
        mode={pickerMode ?? 'exit'}
        doubleEncryption={settings.doubleEncryption}
        entryServer={entryServer}
        exitServer={exitServer}
        onClose={() => setPickerMode(null)}
        onSelect={(server) => {
          if (pickerMode === 'entry') {
            handleSelectEntryServer(server);
          } else {
            handleSelectExitServer(server);
          }
        }}
      />
    </div>
  );
}
