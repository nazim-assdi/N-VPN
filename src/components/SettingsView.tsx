import { KeyRound, Laptop, Moon, RefreshCw, ShieldCheck, Sun } from 'lucide-react';
import type { KeyMaterial } from '../core/crypto';

interface SettingsViewProps {
  darkMode: boolean;
  onToggleDarkMode: () => void;
  deviceOs: string;
  keys: KeyMaterial;
  keyError: string | null;
  rotatingKeys: boolean;
  onRotateKeys: () => void;
}

function SettingRow({ title, description, detail }: { title: string; description: string; detail: string }) {
  return (
    <div className="flex flex-col gap-1 border-b border-slate-100 py-4 last:border-b-0 dark:border-slate-800 sm:flex-row sm:items-center sm:justify-between sm:gap-6">
      <div className="min-w-0">
        <p className="text-sm font-semibold text-slate-900 dark:text-slate-100">{title}</p>
        <p className="mt-1 text-xs leading-5 text-slate-500 dark:text-slate-400">{description}</p>
      </div>
      <span className="shrink-0 text-xs font-medium text-slate-500 dark:text-slate-400 sm:text-right">{detail}</span>
    </div>
  );
}

export function SettingsView({
  darkMode,
  onToggleDarkMode,
  deviceOs,
  keys,
  keyError,
  rotatingKeys,
  onRotateKeys,
}: SettingsViewProps) {
  return (
    <div className="mx-auto max-w-3xl space-y-7">
      <div>
        <h1 className="text-3xl font-bold tracking-tight">Settings</h1>
        <p className="mt-2 text-sm text-slate-500 dark:text-slate-400">Manage the settings that belong to your VPN connection.</p>
      </div>

      <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900 sm:p-6">
        <div className="mb-2 flex items-center gap-3">
          <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-200">
            {darkMode ? <Moon className="h-5 w-5" /> : <Sun className="h-5 w-5" />}
          </span>
          <div>
            <h2 className="font-semibold">Appearance</h2>
            <p className="text-xs text-slate-500 dark:text-slate-400">Choose a comfortable theme.</p>
          </div>
        </div>
        <div className="flex items-center justify-between gap-4 border-t border-slate-100 pt-4 dark:border-slate-800">
          <div>
            <p className="text-sm font-semibold">Dark theme</p>
            <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">Reduce screen brightness in low-light environments.</p>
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
          <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-200"><Laptop className="h-5 w-5" /></span>
          <div>
            <h2 className="font-semibold">VPN locations</h2>
            <p className="text-xs text-slate-500 dark:text-slate-400">Only real, deployed gateways will be listed.</p>
          </div>
        </div>
        <div className="rounded-xl border border-dashed border-slate-300 px-4 py-5 text-center dark:border-slate-700">
          <p className="text-sm font-semibold">No VPN locations configured</p>
          <p className="mx-auto mt-1 max-w-md text-xs leading-5 text-slate-500 dark:text-slate-400">Sample countries and placeholder servers have been removed. A location will appear here after its VPN gateway is deployed and registered.</p>
        </div>
      </section>

      <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900 sm:p-6">
        <div className="mb-2 flex items-center gap-3">
          <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-200"><ShieldCheck className="h-5 w-5" /></span>
          <div>
            <h2 className="font-semibold">Connection & protection</h2>
            <p className="text-xs text-slate-500 dark:text-slate-400">Options related to your VPN tunnel.</p>
          </div>
        </div>
        <SettingRow title="Protocol" description="The Android client is built around WireGuard. Desktop native tunnel adapters are not yet integrated." detail="WireGuard" />
        <SettingRow title="Multi-hop" description="Entry-to-Exit routing needs two deployed gateways and a verified route." detail="Requires two servers" />
        <SettingRow title="Kill switch" description="Operating-system traffic blocking must be integrated with the native tunnel service." detail="OS integration required" />
        <SettingRow title="DNS & IPv6 protection" description="These protections must be enforced by the tunnel and verified on each supported platform." detail="Tunnel setup required" />
        <SettingRow title="Rosenpass bridge security" description="Rosenpass is intended for the Entry-to-Exit WireGuard link, not as a client-side connection toggle." detail="Server setup required" />
      </section>

      <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900 sm:p-6">
        <div className="mb-2 flex items-center gap-3">
          <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-200"><KeyRound className="h-5 w-5" /></span>
          <div>
            <h2 className="font-semibold">Device security</h2>
            <p className="text-xs text-slate-500 dark:text-slate-400">The device key is generated locally in this app.</p>
          </div>
        </div>
        <div className="mt-4 rounded-xl bg-slate-50 p-4 dark:bg-slate-800/70">
          <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">Current device</p>
          <p className="mt-1 text-sm font-bold">{deviceOs}</p>
          <p className="mt-4 text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">Public key fingerprint</p>
          <p className="mt-1 break-all font-mono text-xs text-slate-700 dark:text-slate-300">{keys.keyFingerprint}</p>
          <p className="mt-2 text-xs text-slate-500 dark:text-slate-400">{keys.algorithm}</p>
        </div>
        {keyError && <p role="alert" className="mt-3 text-xs text-rose-600 dark:text-rose-400">{keyError}</p>}
        <button
          type="button"
          onClick={onRotateKeys}
          disabled={rotatingKeys}
          className="mt-4 inline-flex min-h-10 items-center gap-2 rounded-lg border border-slate-200 px-4 py-2 text-sm font-semibold text-slate-700 transition-colors hover:bg-slate-50 disabled:cursor-wait disabled:opacity-60 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800"
        >
          <RefreshCw className={`h-4 w-4 ${rotatingKeys ? 'animate-spin' : ''}`} />
          Regenerate device key
        </button>
      </section>

      <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900 sm:p-6">
        <div className="mb-2 flex items-center gap-3">
          <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-200"><ShieldCheck className="h-5 w-5" /></span>
          <div>
            <h2 className="font-semibold">Bridges</h2>
            <p className="text-xs text-slate-500 dark:text-slate-400">Bridge settings are kept here, away from the main connection screen.</p>
          </div>
        </div>
        <SettingRow title="Obfuscated transports" description="obfs4, WebTunnel, AmneziaWG and Shadowsocks require a matching deployed relay and native client integration." detail="No bridge configured" />
      </section>
    </div>
  );
}
