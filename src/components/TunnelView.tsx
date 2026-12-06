import {
  ArrowLeftRight,
  ArrowRight,
  Check,
  ChevronDown,
  Copy,
  KeyRound,
  Lock,
  RefreshCw,
  Shield,
  ShieldAlert,
  ShieldCheck,
  Trash2,
  Zap,
} from 'lucide-react';
import { useState } from 'react';
import { DEPLOYMENT_STATUS } from '../core/deploymentStatus';
import type { KeyMaterial } from '../core/crypto';
import { VPN_SERVERS, countryCodeToFlag, type VpnServer } from '../core/servers';
import {
  OBFUSCATION_META,
  formatDuration,
  type BridgeRelay,
  type ConnectionState,
  type TunnelSettings,
  type TunnelSummary,
} from '../core/vpnEngine';

interface TunnelViewProps {
  connectionState: ConnectionState;
  elapsedSeconds: number;
  entryServer: VpnServer;
  exitServer: VpnServer;
  settings: TunnelSettings;
  summary: TunnelSummary;
  keys: KeyMaterial;
  activeBridge?: BridgeRelay;
  isRotatingKeys: boolean;
  onToggleConnect: () => void;
  onQuickFastest: () => void;
  onUpdateSettings: (patch: Partial<TunnelSettings>) => void;
  onRotateKeys: () => void;
  onWipeSession: () => void;
  onSwapEntryExit: () => void;
  onOpenCountryPicker: (mode: 'entry' | 'exit') => void;
  onSelectPresetCountry: (code: string) => void;
  onNavigate: (tab: 'locations' | 'bridges' | 'devices') => void;
}

interface SwitchRowProps {
  id: string;
  label: string;
  description: string;
  checked: boolean;
  onToggle: () => void;
}

function SwitchRow({ id, label, description, checked, onToggle }: SwitchRowProps) {
  return (
    <div className="flex items-center justify-between gap-4 py-3.5">
      <div className="min-w-0">
        <label
          htmlFor={id}
          className="block cursor-pointer text-sm font-medium text-slate-900 dark:text-slate-100"
        >
          {label}
        </label>
        <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">{description}</p>
      </div>
      <button
        id={id}
        type="button"
        role="switch"
        aria-checked={checked}
        aria-label={label}
        onClick={onToggle}
        className={`relative inline-flex h-6 w-11 shrink-0 cursor-pointer items-center rounded-full border transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-600 ${
          checked
            ? 'border-emerald-600 bg-emerald-600 dark:border-emerald-500 dark:bg-emerald-500'
            : 'border-slate-300 bg-slate-200 dark:border-slate-700 dark:bg-slate-800'
        }`}
      >
        <span
          className={`inline-block h-4 w-4 rounded-full bg-white shadow-xs transition-transform ${
            checked ? 'translate-x-5.5' : 'translate-x-1'
          }`}
        />
      </button>
    </div>
  );
}

const SMART_PRESET_CODES = ['CH', 'IS', 'SG', 'JP', 'NL', 'US', 'BD'];

export function TunnelView({
  connectionState,
  elapsedSeconds,
  entryServer,
  exitServer,
  settings,
  summary,
  keys,
  activeBridge,
  isRotatingKeys,
  onToggleConnect,
  onQuickFastest,
  onUpdateSettings,
  onRotateKeys,
  onWipeSession,
  onSwapEntryExit,
  onOpenCountryPicker,
  onSelectPresetCountry,
  onNavigate,
}: TunnelViewProps) {
  const [copiedIp, setCopiedIp] = useState(false);

  const isConnected = connectionState === 'connected';
  const isConnecting = connectionState === 'connecting';

  const handleCopyExitIp = async () => {
    try {
      await navigator.clipboard.writeText(summary.exitIp);
      setCopiedIp(true);
      window.setTimeout(() => setCopiedIp(false), 1600);
    } catch {
      setCopiedIp(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Primary Connection Control Surface */}
      <section
        aria-label="VPN Tunnel Status and Connection"
        className="rounded-xl border border-slate-200 bg-white p-6 dark:border-slate-800 dark:bg-slate-900"
      >
        <div className="flex flex-col gap-6 lg:flex-row lg:items-start lg:justify-between">
          <div className="min-w-0 flex-1 space-y-2.5">
            <div className="flex items-center gap-2.5">
              {isConnected ? (
                <ShieldCheck className="h-5 w-5 shrink-0 text-emerald-600 dark:text-emerald-400" />
              ) : isConnecting ? (
                <RefreshCw className="h-5 w-5 shrink-0 animate-spin text-blue-600 dark:text-blue-400" />
              ) : (
                <ShieldAlert className="h-5 w-5 shrink-0 text-slate-400 dark:text-slate-500" />
              )}
              <span
                data-testid="tunnel-status"
                className={`text-sm font-semibold ${
                  isConnected
                    ? 'text-emerald-700 dark:text-emerald-400'
                    : isConnecting
                      ? 'text-blue-700 dark:text-blue-400'
                      : 'text-slate-600 dark:text-slate-400'
                }`}
              >
                {isConnected
                  ? 'Tunnel Active (backend verification required)'
                  : isConnecting
                    ? 'Negotiating Ephemeral Keys...'
                    : 'Unprotected — Tunnel Standby'}
              </span>
            </div>

            <h1 className="headline-balance text-2xl font-semibold tracking-tight text-slate-900 sm:text-3xl dark:text-slate-50">
              {settings.doubleEncryption
                ? `${entryServer.country} -> ${exitServer.country}`
                : `${exitServer.country} · ${exitServer.city}`}
            </h1>

            <p className="text-sm text-slate-600 dark:text-slate-400">
              {settings.doubleEncryption
                ? `Two-hop selection preview only — no relay path is deployed (${entryServer.city} -> ${exitServer.city})`
                : `${exitServer.jurisdictionNote}`}
              {' · '}
              {OBFUSCATION_META[settings.obfuscation].name}
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-3 shrink-0">
            <button
              type="button"
              onClick={onQuickFastest}
              className="inline-flex min-h-[44px] items-center gap-2 rounded-lg border border-slate-200 bg-white px-4 py-2.5 text-sm font-medium text-slate-700 transition-colors hover:bg-slate-50 whitespace-nowrap shrink-0 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:bg-slate-700/70"
            >
              <Zap className="h-4 w-4 text-slate-500 dark:text-slate-400" />
              Fastest Preview
            </button>

            <button
              type="button"
              onClick={onToggleConnect}
              disabled={!DEPLOYMENT_STATUS.vpnBackendConfigured || isConnecting}
              className={`inline-flex min-h-[44px] items-center justify-center gap-2 rounded-lg px-6 py-2.5 text-sm font-semibold transition-colors whitespace-nowrap shrink-0 focus-visible:outline-2 focus-visible:outline-offset-2 ${
                isConnected
                  ? 'border border-slate-300 bg-slate-900 text-white hover:bg-slate-800 focus-visible:outline-slate-900 dark:border-slate-700 dark:bg-slate-100 dark:text-slate-950 dark:hover:bg-slate-200'
                  : 'bg-emerald-600 text-white hover:bg-emerald-700 focus-visible:outline-emerald-600 disabled:opacity-60 dark:bg-emerald-500 dark:text-slate-950 dark:hover:bg-emerald-400'
              }`}
            >
              <Lock className="h-4 w-4" />
              {!DEPLOYMENT_STATUS.vpnBackendConfigured ? 'Backend unavailable' : isConnected ? 'Disconnect' : isConnecting ? 'Connecting...' : 'Connect Now'}
            </button>
          </div>
        </div>

        {/* Smart Interactive Country Selector Bar */}
        <div className="mt-6 border-t border-slate-100 pt-5 dark:border-slate-800">
          <div className="flex flex-col gap-3 md:flex-row md:items-center">
            {settings.doubleEncryption && (
              <>
                <button
                  type="button"
                  onClick={() => onOpenCountryPicker('entry')}
                  aria-label={`Change entry country, currently ${entryServer.country}`}
                  className="flex min-h-[52px] flex-1 items-center justify-between gap-3 rounded-lg border border-slate-200 bg-slate-50/70 px-4 py-2.5 text-left transition-colors hover:border-slate-300 hover:bg-slate-100/70 dark:border-slate-700 dark:bg-slate-800/50 dark:hover:border-slate-600 dark:hover:bg-slate-800"
                >
                  <div className="flex min-w-0 items-center gap-3">
                    <span aria-hidden="true" className="text-xl leading-none">
                      {countryCodeToFlag(entryServer.countryCode)}
                    </span>
                    <div className="min-w-0">
                      <p className="text-xs text-slate-500 dark:text-slate-400">Entry Country</p>
                      <p className="truncate text-sm font-semibold text-slate-900 dark:text-slate-100">
                        {entryServer.country} · {entryServer.city}
                      </p>
                    </div>
                  </div>
                  <div className="flex items-center gap-2 shrink-0">
                    <span className="font-mono text-xs text-slate-500 tabular-nums dark:text-slate-400">
                      {entryServer.latencyMs} ms
                    </span>
                    <ChevronDown className="h-4 w-4 text-slate-400" />
                  </div>
                </button>

                <button
                  type="button"
                  onClick={onSwapEntryExit}
                  aria-label="Swap entry and exit countries"
                  className="inline-flex h-10 w-10 shrink-0 items-center justify-center self-center rounded-lg border border-slate-200 bg-white text-slate-600 transition-colors hover:bg-slate-50 hover:text-slate-900 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300 dark:hover:bg-slate-700"
                >
                  <ArrowLeftRight className="h-4 w-4" />
                </button>
              </>
            )}

            <button
              type="button"
              onClick={() => onOpenCountryPicker('exit')}
              aria-label={`Change exit country, currently ${exitServer.country}`}
              className="flex min-h-[52px] flex-1 items-center justify-between gap-3 rounded-lg border border-slate-200 bg-slate-50/70 px-4 py-2.5 text-left transition-colors hover:border-slate-300 hover:bg-slate-100/70 dark:border-slate-700 dark:bg-slate-800/50 dark:hover:border-slate-600 dark:hover:bg-slate-800"
            >
              <div className="flex min-w-0 items-center gap-3">
                <span aria-hidden="true" className="text-xl leading-none">
                  {countryCodeToFlag(exitServer.countryCode)}
                </span>
                <div className="min-w-0">
                  <p className="text-xs text-slate-500 dark:text-slate-400">
                    {settings.doubleEncryption ? 'Exit Country' : 'Selected Country'}
                  </p>
                  <p className="truncate text-sm font-semibold text-slate-900 dark:text-slate-100">
                    {exitServer.country} · {exitServer.city}
                  </p>
                </div>
              </div>
              <div className="flex items-center gap-2 shrink-0">
                <span className="font-mono text-xs text-slate-500 tabular-nums dark:text-slate-400">
                  {exitServer.latencyMs} ms
                </span>
                <ChevronDown className="h-4 w-4 text-slate-400" />
              </div>
            </button>

            <button
              type="button"
              onClick={() => onOpenCountryPicker('exit')}
              className="inline-flex min-h-[52px] items-center justify-center gap-2 rounded-lg border border-slate-200 bg-white px-4 text-xs font-medium text-slate-700 transition-colors hover:bg-slate-50 whitespace-nowrap shrink-0 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:bg-slate-700"
            >
              All {VPN_SERVERS.length} Countries
            </button>
          </div>

          {/* Quick-Select Country Strip */}
          <div className="mt-3 flex flex-wrap items-center gap-1.5">
            <span className="mr-1 text-xs text-slate-500 dark:text-slate-400">Quick switch:</span>
            {SMART_PRESET_CODES.map((code) => {
              const target = VPN_SERVERS.find((s) => s.countryCode === code);
              if (!target) return null;
              const isActive = exitServer.countryCode === code;
              return (
                <button
                  key={code}
                  type="button"
                  onClick={() => onSelectPresetCountry(code)}
                  className={`inline-flex min-h-[30px] items-center gap-1.5 rounded-md px-2.5 py-1 text-xs font-medium transition-colors whitespace-nowrap ${
                    isActive
                      ? 'bg-slate-900 text-white dark:bg-slate-100 dark:text-slate-950'
                      : 'bg-slate-100 text-slate-700 hover:bg-slate-200/80 dark:bg-slate-800 dark:text-slate-300 dark:hover:bg-slate-700'
                  }`}
                >
                  <span aria-hidden="true">{countryCodeToFlag(code)}</span>
                  <span>{target.country}</span>
                </button>
              );
            })}
          </div>
        </div>

        {/* Metrics Row */}
        <div className="mt-5 grid grid-cols-2 gap-4 border-t border-slate-100 pt-5 sm:grid-cols-4 dark:border-slate-800">
          <div>
            <p className="text-xs text-slate-500 dark:text-slate-400">Virtual Exit IP</p>
            <div className="mt-1 flex items-center gap-2">
              <span className="font-mono text-sm font-medium text-slate-900 tabular-nums dark:text-slate-100">
                {isConnected ? summary.exitIp : 'Unmasked'}
              </span>
              {isConnected && (
                <button
                  type="button"
                  onClick={handleCopyExitIp}
                  aria-label="Copy virtual exit IP"
                  className="rounded p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700 dark:hover:bg-slate-800 dark:hover:text-slate-200"
                >
                  {copiedIp ? <Check className="h-3.5 w-3.5 text-emerald-600" /> : <Copy className="h-3.5 w-3.5" />}
                </button>
              )}
            </div>
          </div>

          <div>
            <p className="text-xs text-slate-500 dark:text-slate-400">Session Duration</p>
            <p className="mt-1 font-mono text-sm font-medium text-slate-900 tabular-nums dark:text-slate-100">
              {isConnected ? formatDuration(elapsedSeconds) : '00:00:00'}
            </p>
          </div>

          <div>
            <p className="text-xs text-slate-500 dark:text-slate-400">Sample Latency (not live)</p>
            <p className="mt-1 font-mono text-sm font-medium text-slate-900 tabular-nums dark:text-slate-100">
              {summary.effectiveLatencyMs} ms
            </p>
          </div>

          <div>
            <p className="text-xs text-slate-500 dark:text-slate-400">DNS & MTU</p>
            <p className="mt-1 font-mono text-sm font-medium text-slate-900 tabular-nums dark:text-slate-100">
              {settings.dnsLeakShield ? 'DoH Shield' : 'Standard'} · {summary.mtu}
            </p>
          </div>
        </div>
      </section>

      {/* Route & Cryptographic Layers */}
      <section
        aria-label="Cryptographic Route Path"
        className="rounded-xl border border-slate-200 bg-white p-6 dark:border-slate-800 dark:bg-slate-900"
      >
        <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h2 className="text-base font-semibold text-slate-900 dark:text-slate-100">
              VPN Route Preview (Not an Active Tunnel)
            </h2>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              {settings.doubleEncryption
                ? 'Two-hop selection is a preview only; no two-relay tunnel or routing backend is provisioned in this build.'
                : 'Preview only — no live native tunnel or verified RAM-only server is active.'}
            </p>
          </div>
          <button
            type="button"
            onClick={() => onNavigate('locations')}
            className="self-start text-xs font-medium text-blue-600 hover:underline whitespace-nowrap shrink-0 dark:text-blue-400"
          >
            Browse Full Directory
          </button>
        </div>

        <div className="mt-5 grid grid-cols-1 divide-y divide-slate-100 border-t border-slate-100 pt-2 md:grid-cols-4 md:divide-x md:divide-y-0 md:pt-4 dark:divide-slate-800 dark:border-slate-800">
          <div className="py-3 md:py-0 md:pr-4">
            <p className="text-xs font-medium text-slate-500 dark:text-slate-400">01. Local Device</p>
            <p className="mt-1 text-sm font-semibold text-slate-900 dark:text-slate-100">
              Ephemeral Client
            </p>
            <p className="mt-1 truncate font-mono text-xs text-slate-500 dark:text-slate-400">
              {keys.keyFingerprint}
            </p>
          </div>

          <div className="py-3 md:px-4 md:py-0">
            <p className="text-xs font-medium text-slate-500 dark:text-slate-400">02. Firewall Bridge</p>
            <p className="mt-1 text-sm font-semibold text-slate-900 dark:text-slate-100">
              {settings.obfuscation === 'none'
                ? 'Direct UDP 51820'
                : OBFUSCATION_META[settings.obfuscation].shortLabel}
            </p>
            <p className="mt-1 truncate font-mono text-xs text-slate-500 dark:text-slate-400">
              {settings.obfuscation === 'none'
                ? 'Unobfuscated WireGuard'
                : activeBridge?.endpoint ?? `${entryServer.endpointHost}:443`}
            </p>
          </div>

          <div className="py-3 md:px-4 md:py-0">
            <p className="text-xs font-medium text-slate-500 dark:text-slate-400">
              03. {settings.doubleEncryption ? 'Entry Relay' : 'Tunnel Mode'}
            </p>
            <p className="mt-1 text-sm font-semibold text-slate-900 dark:text-slate-100">
              {settings.doubleEncryption
                ? `${entryServer.city}, ${entryServer.countryCode}`
                : 'Single-Hop Preview'}
            </p>
            <p className="mt-1 truncate font-mono text-xs text-slate-500 dark:text-slate-400">
              {settings.doubleEncryption ? 'WireGuard cipher (when provisioned)' : 'Bypassed'}
            </p>
          </div>

          <div className="py-3 md:py-0 md:pl-4">
            <p className="text-xs font-medium text-slate-500 dark:text-slate-400">04. Exit Node</p>
            <p className="mt-1 text-sm font-semibold text-slate-900 dark:text-slate-100">
              {exitServer.city}, {exitServer.countryCode}
            </p>
            <p className="mt-1 truncate font-mono text-xs text-slate-500 dark:text-slate-400">
              {settings.doubleEncryption ? 'Second hop not provisioned' : 'ChaCha20-Poly1305'}
            </p>
          </div>
        </div>
      </section>

      {/* Two-Column Protection Controls & Key Hygiene */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <section
          aria-label="Privacy and Firewall Protection Controls"
          className="rounded-xl border border-slate-200 bg-white p-6 lg:col-span-7 dark:border-slate-800 dark:bg-slate-900"
        >
          <div className="flex items-center justify-between gap-4">
            <h2 className="text-base font-semibold text-slate-900 dark:text-slate-100">
              Tunnel Hardening Controls
            </h2>
            <button
              type="button"
              onClick={() => onNavigate('bridges')}
              className="inline-flex items-center gap-1 text-xs font-medium text-blue-600 hover:underline whitespace-nowrap shrink-0 dark:text-blue-400"
            >
              Advanced Bridges
              <ArrowRight className="h-3.5 w-3.5" />
            </button>
          </div>

          <div className="mt-3 divide-y divide-slate-100 dark:divide-slate-800">
            <SwitchRow
              id="switch-double-encryption"
              label="Two-Hop Route Preview"
              description="Selects two endpoints in this preview; real two-relay routing and separate peer keys are not configured yet."
              checked={settings.doubleEncryption}
              onToggle={() => onUpdateSettings({ doubleEncryption: !settings.doubleEncryption })}
            />
            <SwitchRow
              id="switch-obfuscation"
              label="Obfuscated Firewall Bridge"
              description="Disguise VPN handshake packets with AmneziaWG / obfs4 to bypass national DPI firewalls."
              checked={settings.obfuscation !== 'none'}
              onToggle={() =>
                onUpdateSettings({
                  obfuscation: settings.obfuscation === 'none' ? 'obfs4' : 'none',
                })
              }
            />
            <SwitchRow
              id="switch-killswitch"
              label="System Kill Switch (OS integration required)"
              description="Requires native OS firewall or Always-on VPN integration; this browser UI cannot block system traffic."
              checked={settings.killSwitch && DEPLOYMENT_STATUS.systemKillSwitchEnforced}
              onToggle={() => onUpdateSettings({ killSwitch: !settings.killSwitch })}
            />
            <SwitchRow
              id="switch-dns-shield"
              label="DNS & IPv6 Protection (unverified)"
              description="Requires verified tunnel DNS routes and OS-level IPv6 enforcement; a UI selection alone does not prevent leaks."
              checked={settings.dnsLeakShield && DEPLOYMENT_STATUS.dnsLeakProtectionVerified}
              onToggle={() => onUpdateSettings({ dnsLeakShield: !settings.dnsLeakShield })}
            />
          </div>
        </section>

        <section
          aria-label="Ephemeral Cryptographic Identity"
          className="flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-6 lg:col-span-5 dark:border-slate-800 dark:bg-slate-900"
        >
          <div>
            <div className="flex items-center gap-2">
              <KeyRound className="h-4 w-4 text-slate-600 dark:text-slate-400" />
              <h2 className="text-base font-semibold text-slate-900 dark:text-slate-100">
                Client Key Material (Preview)
              </h2>
            </div>
            <p className="mt-1.5 text-xs leading-relaxed text-slate-500 dark:text-slate-400">
              Keys are generated locally via Web Crypto when supported; they are not installed into a live tunnel or verified against a provisioned peer.
            </p>

            <dl className="mt-4 space-y-3 border-t border-slate-100 pt-4 text-xs dark:border-slate-800">
              <div className="flex items-center justify-between gap-3">
                <dt className="text-slate-500 dark:text-slate-400">Cipher Suite</dt>
                <dd className="truncate font-mono font-medium text-slate-800 dark:text-slate-200">
                  {summary.cipherLayers[0]}
                </dd>
              </div>
              <div className="flex items-center justify-between gap-3">
                <dt className="text-slate-500 dark:text-slate-400">Public Key</dt>
                <dd className="max-w-[200px] truncate font-mono text-slate-800 dark:text-slate-200">
                  {keys.publicKey}
                </dd>
              </div>
              <div className="flex items-center justify-between gap-3">
                <dt className="text-slate-500 dark:text-slate-400">Key Fingerprint</dt>
                <dd className="max-w-[200px] truncate font-mono text-slate-800 dark:text-slate-200">
                  {keys.keyFingerprint}
                </dd>
              </div>
              <div className="flex items-center justify-between gap-3">
                <dt className="text-slate-500 dark:text-slate-400">Server Storage</dt>
                <dd className="font-medium text-emerald-700 dark:text-emerald-400">
                  Unverified / Not Configured
                </dd>
              </div>
            </dl>
          </div>

          <div className="mt-6 flex flex-wrap items-center gap-3 border-t border-slate-100 pt-4 dark:border-slate-800">
            <button
              type="button"
              onClick={onRotateKeys}
              disabled={isRotatingKeys}
              className="inline-flex min-h-[40px] flex-1 items-center justify-center gap-2 rounded-lg border border-slate-200 bg-white px-3.5 py-2 text-xs font-medium text-slate-700 transition-colors hover:bg-slate-50 whitespace-nowrap dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:bg-slate-700"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${isRotatingKeys ? 'animate-spin' : ''}`} />
              Rotate Ephemeral Keys
            </button>

            <button
              type="button"
              onClick={onWipeSession}
              className="inline-flex min-h-[40px] items-center justify-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3.5 py-2 text-xs font-medium text-slate-600 transition-colors hover:border-red-200 hover:bg-red-50 hover:text-red-700 whitespace-nowrap dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300 dark:hover:border-red-900 dark:hover:bg-red-950/40 dark:hover:text-red-400"
            >
              <Trash2 className="h-3.5 w-3.5" />
              Wipe Session
            </button>
          </div>
        </section>
      </div>

      {/* Cross-OS quick callout strip */}
      <section
        aria-label="Operating System Integration"
        className="flex flex-col items-start justify-between gap-4 rounded-xl border border-slate-200 bg-white px-6 py-4 sm:flex-row sm:items-center dark:border-slate-800 dark:bg-slate-900"
      >
        <div className="flex items-center gap-3">
          <Shield className="h-5 w-5 shrink-0 text-slate-600 dark:text-slate-400" />
          <div>
            <p className="text-sm font-medium text-slate-900 dark:text-slate-100">
              Native Integration Across macOS, Windows, Linux, iOS, Android & OpenWrt
            </p>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Export your active double-encrypted or obfs4 bridge profile with one click or scan via QR.
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={() => onNavigate('devices')}
          className="inline-flex min-h-[40px] items-center gap-1.5 rounded-lg bg-slate-900 px-4 py-2 text-xs font-medium text-white transition-colors hover:bg-slate-800 whitespace-nowrap shrink-0 dark:bg-slate-100 dark:text-slate-950 dark:hover:bg-slate-200"
        >
          Export OS Config
          <ArrowRight className="h-3.5 w-3.5" />
        </button>
      </section>
    </div>
  );
}
