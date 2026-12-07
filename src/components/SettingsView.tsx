import { Check, Copy, KeyRound, Moon, Power, RefreshCw, ShieldCheck, Sun, Waypoints, Wifi } from 'lucide-react';
import { useState } from 'react';

type DeviceKeyInfo = { publicKey: string; fingerprint: string };

interface SettingsViewProps {
  darkMode: boolean;
  onToggleDarkMode: () => void;
  autoConnectEnabled: boolean;
  autoConnectBusy: boolean;
  autoConnectError: string | null;
  onToggleAutoConnect: (enabled: boolean) => void;
  profileJson: string;
  onProfileJsonChange: (value: string) => void;
  profileImported: boolean;
  location: string | null;
  keyInfo: DeviceKeyInfo | null;
  keyError: string | null;
  busy: boolean;
  onGenerateKey: () => void;
  onImportProfile: () => void;
  onWipeDevice: () => void;
}

function SettingRow({ title, description, value }: { title: string; description: string; value: string }) {
  return (
    <div className="flex flex-col gap-1 border-b border-slate-100 py-4 last:border-b-0 dark:border-slate-800 sm:flex-row sm:items-center sm:justify-between sm:gap-6">
      <div className="min-w-0">
        <p className="text-sm font-semibold text-slate-900 dark:text-slate-100">{title}</p>
        <p className="mt-1 text-xs leading-5 text-slate-500 dark:text-slate-400">{description}</p>
      </div>
      <span className="shrink-0 text-xs font-medium text-slate-500 dark:text-slate-400 sm:text-right">{value}</span>
    </div>
  );
}

export function SettingsView({
  darkMode,
  onToggleDarkMode,
  autoConnectEnabled,
  autoConnectBusy,
  autoConnectError,
  onToggleAutoConnect,
  profileJson,
  onProfileJsonChange,
  profileImported,
  location,
  keyInfo,
  keyError,
  busy,
  onGenerateKey,
  onImportProfile,
  onWipeDevice,
}: SettingsViewProps) {
  const nativeDesktop = typeof window !== 'undefined' && Boolean(window.__TAURI_INTERNALS__);
  const [publicKeyCopied, setPublicKeyCopied] = useState(false);

  const copyPublicKey = async () => {
    if (!keyInfo?.publicKey) return;
    try {
      await navigator.clipboard.writeText(keyInfo.publicKey);
      setPublicKeyCopied(true);
    } catch {
      setPublicKeyCopied(false);
    }
  };
  return (
    <div className="mx-auto max-w-3xl space-y-7">
      <div>
        <h1 className="text-3xl font-bold tracking-tight">Settings</h1>
        <p className="mt-2 text-sm text-slate-500 dark:text-slate-400">VPN connection, server profile and security settings.</p>
      </div>

      <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900 sm:p-6">
        <div className="mb-2 flex items-center gap-3">
          <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-200">
            {darkMode ? <Moon className="h-5 w-5" /> : <Sun className="h-5 w-5" />}
          </span>
          <div>
            <h2 className="font-semibold">Appearance</h2>
            <p className="text-xs text-slate-500 dark:text-slate-400">Choose a comfortable display theme.</p>
          </div>
        </div>
        <div className="flex items-center justify-between gap-4 border-t border-slate-100 pt-4 dark:border-slate-800">
          <div>
            <p className="text-sm font-semibold">Dark theme</p>
            <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">Use a low-glare dark interface.</p>
          </div>
          <button
            type="button"
            role="switch"
            aria-checked={darkMode}
            onClick={onToggleDarkMode}
            className={`relative inline-flex h-6 w-11 shrink-0 items-center rounded-full transition-colors ${darkMode ? 'bg-emerald-600' : 'bg-slate-300 dark:bg-slate-700'}`}
          >
            <span className={`h-4 w-4 rounded-full bg-white shadow transition-transform ${darkMode ? 'translate-x-6' : 'translate-x-1'}`} />
          </button>
        </div>
      </section>

      <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900 sm:p-6">
        <div className="mb-2 flex items-center gap-3">
          <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-emerald-50 text-emerald-700 dark:bg-emerald-950/40 dark:text-emerald-300"><Power className="h-5 w-5" /></span>
          <div>
            <h2 className="font-semibold">Auto-connect & Kill Switch</h2>
            <p className="text-xs text-slate-500 dark:text-slate-400">Start N-VPN with your computer and block traffic outside the VPN.</p>
          </div>
        </div>
        <div className="flex items-center justify-between gap-5 border-t border-slate-100 pt-4 dark:border-slate-800">
          <div className="min-w-0">
            <p className="text-sm font-semibold">Connect automatically at startup</p>
            <p className="mt-1 text-xs leading-5 text-slate-500 dark:text-slate-400">
              The OS tunnel service runs even when this window is closed. Windows uses WireGuard's full-tunnel firewall; Linux installs a boot-time nftables guard before the tunnel service.
            </p>
          </div>
          <button
            type="button"
            role="switch"
            aria-checked={autoConnectEnabled}
            aria-label="Auto-connect and system kill switch"
            onClick={() => onToggleAutoConnect(!autoConnectEnabled)}
            disabled={!nativeDesktop || autoConnectBusy || (!profileImported && !autoConnectEnabled)}
            className={`relative inline-flex h-7 w-12 shrink-0 items-center rounded-full transition-colors disabled:cursor-not-allowed disabled:opacity-50 ${autoConnectEnabled ? 'bg-emerald-600' : 'bg-slate-300 dark:bg-slate-700'}`}
          >
            <span className={`h-5 w-5 rounded-full bg-white shadow transition-transform ${autoConnectEnabled ? 'translate-x-6' : 'translate-x-1'}`} />
          </button>
        </div>
        {autoConnectBusy && <p className="mt-3 text-xs text-slate-500 dark:text-slate-400">Updating system startup and firewall services…</p>}
        {autoConnectError && <p role="alert" className="mt-3 text-xs text-rose-600 dark:text-rose-400">{autoConnectError}</p>}
        {!profileImported && !autoConnectEnabled && <p className="mt-3 text-xs text-amber-700 dark:text-amber-300">Import a real server profile first. Auto-connect is disabled until a valid tunnel can be started.</p>}
        <p className="mt-3 text-xs leading-5 text-slate-500 dark:text-slate-400">
          When switched off, boot auto-start is removed. An already running tunnel stays connected until you press Disconnect. Shutting down the computer stops its apps and services normally.
        </p>
      </section>

      <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900 sm:p-6">
        <div className="mb-2 flex items-center gap-3">
          <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-200"><Wifi className="h-5 w-5" /></span>
          <div>
            <h2 className="font-semibold">VPN location & profile</h2>
            <p className="text-xs text-slate-500 dark:text-slate-400">Only a provisioned server profile can be selected.</p>
          </div>
        </div>

        <div className="my-4 rounded-xl border border-slate-200 bg-slate-50 p-4 dark:border-slate-700 dark:bg-slate-800/60">
          <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">Current VPN location</p>
          <p className="mt-1 text-base font-bold">{profileImported ? location || 'Assigned gateway' : 'No location configured'}</p>
          <p className="mt-1 text-xs leading-5 text-slate-500 dark:text-slate-400">{profileImported ? 'A device profile is installed.' : 'A location appears after an Entry/Exit gateway is deployed and an enrollment profile is issued.'}</p>
        </div>

        <div className="space-y-3">
          <div>
            <label htmlFor="nvpn-profile-json" className="block text-sm font-semibold">Import enrollment profile</label>
            <p className="mt-1 text-xs leading-5 text-slate-500 dark:text-slate-400">Paste the one-time JSON profile issued by the trusted gateway operator. N-VPN validates that it matches this device's public key.</p>
          </div>
          <textarea
            id="nvpn-profile-json"
            value={profileJson}
            onChange={event => onProfileJsonChange(event.target.value)}
            rows={6}
            spellCheck={false}
            autoComplete="off"
            placeholder='{"clientPublicKey":"…","clientAddress":"10.64.0.2/32",…}'
            className="w-full resize-y rounded-xl border border-slate-200 bg-white p-3 font-mono text-xs text-slate-800 outline-none transition focus:border-emerald-500 focus:ring-2 focus:ring-emerald-500/15 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-200"
          />
          <button
            type="button"
            onClick={onImportProfile}
            disabled={!nativeDesktop || busy || !keyInfo || !profileJson.trim()}
            className="inline-flex min-h-10 items-center justify-center rounded-lg bg-emerald-600 px-4 py-2 text-sm font-semibold text-white transition hover:bg-emerald-700 disabled:cursor-not-allowed disabled:opacity-50"
          >
            Import & validate profile
          </button>
          {!nativeDesktop && <p className="text-xs text-amber-700 dark:text-amber-300">Profile import runs only in the installed desktop app.</p>}
        </div>
      </section>

      <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900 sm:p-6">
        <div className="mb-2 flex items-center gap-3">
          <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-200"><KeyRound className="h-5 w-5" /></span>
          <div>
            <h2 className="font-semibold">Device identity</h2>
            <p className="text-xs text-slate-500 dark:text-slate-400">The private key is generated locally and never sent to the VPN server.</p>
          </div>
        </div>
        <div className="mt-4 rounded-xl bg-slate-50 p-4 dark:bg-slate-800/70">
          <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">Public key fingerprint</p>
          <p className="mt-1 break-all font-mono text-xs text-slate-700 dark:text-slate-300">{keyInfo?.fingerprint || 'No device key generated'}</p>
          {keyInfo && <p className="mt-3 break-all font-mono text-xs text-slate-700 dark:text-slate-300">{keyInfo.publicKey}</p>}
          {keyInfo && (
            <button
              type="button"
              onClick={copyPublicKey}
              className="mt-3 inline-flex min-h-9 items-center gap-2 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200 dark:hover:bg-slate-800"
            >
              {publicKeyCopied ? <Check className="h-4 w-4 text-emerald-600" /> : <Copy className="h-4 w-4" />}
              {publicKeyCopied ? 'Public key copied' : 'Copy public key'}
            </button>
          )}
        </div>
        {keyInfo && (
          <div className="mt-4 rounded-xl border border-slate-200 p-4 text-xs leading-5 text-slate-600 dark:border-slate-700 dark:text-slate-300">
            <p className="font-semibold text-slate-800 dark:text-slate-100">Next: enroll this device on your VPN gateway</p>
            <ol className="mt-2 list-decimal space-y-1 pl-4">
              <li>Send only the public key above to your trusted N-VPN server operator.</li>
              <li>The operator runs <code>sudo nvpn-enroll-client 'PUBLIC_KEY' 'Device name'</code> on the selected gateway.</li>
              <li>Import the returned one-time enrollment JSON below. Your private key never leaves this device.</li>
            </ol>
            <p className="mt-2 text-amber-700 dark:text-amber-300">Never share the one-time profile or its preshared key in a public chat, issue or log.</p>
          </div>
        )}
        {keyError && <p role="alert" className="mt-3 text-xs text-rose-600 dark:text-rose-400">{keyError}</p>}
        <div className="mt-4 flex flex-wrap gap-2">
          <button
            type="button"
            onClick={onGenerateKey}
            disabled={!nativeDesktop || busy || Boolean(keyInfo)}
            className="inline-flex min-h-10 items-center gap-2 rounded-lg border border-slate-200 px-4 py-2 text-sm font-semibold text-slate-700 transition-colors hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800"
          >
            <KeyRound className="h-4 w-4" />
            Generate device key
          </button>
          <button
            type="button"
            onClick={onWipeDevice}
            disabled={!nativeDesktop || busy || !keyInfo}
            className="inline-flex min-h-10 items-center gap-2 rounded-lg border border-rose-200 px-4 py-2 text-sm font-semibold text-rose-700 transition-colors hover:bg-rose-50 disabled:cursor-not-allowed disabled:opacity-50 dark:border-rose-900 dark:text-rose-300 dark:hover:bg-rose-950/30"
          >
            <RefreshCw className="h-4 w-4" />
            Wipe device profile
          </button>
        </div>
        <p className="mt-3 text-xs text-slate-500 dark:text-slate-400">Wiping removes local keys and configuration. The operator must separately revoke the old server peer.</p>
      </section>

      <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900 sm:p-6">
        <div className="mb-2 flex items-center gap-3">
          <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-200"><ShieldCheck className="h-5 w-5" /></span>
          <div>
            <h2 className="font-semibold">Connection protection</h2>
            <p className="text-xs text-slate-500 dark:text-slate-400">The selected protection must be enforced by the operating system or tunnel.</p>
          </div>
        </div>
        <SettingRow title="WireGuard tunnel" description="Native tunnel integration, using WireGuard service / wg-quick on supported desktop platforms." value="Native adapter" />
        <SettingRow title="Multi-hop" description="Client → Entry → Exit routing; Rosenpass secures the Entry-to-Exit peer." value="Two gateways required" />
        <SettingRow title="Kill switch" description="Android lockdown, Windows tunnel service firewall, and the Linux nftables tunnel guard are platform-managed." value="Platform enforced" />
        <SettingRow title="DNS & IPv6" description="Full IPv4/IPv6 routes are placed in the tunnel; Entry policy drops unallocated IPv6 traffic. DNS uses the Exit resolver." value="Private Exit DNS" />
        <SettingRow title="Rosenpass" description="Post-quantum PSK exchange runs between the Entry and Exit gateways, not on the client." value="Gateway service" />
        <SettingRow title="Bridges" description="Obfuscation transports are only available when the matching real relay service and compatible client transport are deployed." value="Optional / not provisioned" />
        <SettingRow title="Server registry" description="Gateway country and endpoint become selectable only after real servers are registered." value="Live gateways required" />
      </section>
    </div>
  );
}
