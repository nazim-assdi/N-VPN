import { Check, Copy, Plus, ShieldCheck, Trash2 } from 'lucide-react';
import { useState, type FormEvent } from 'react';
import { SecurityArchitecturePanel } from './SecurityArchitecturePanel';
import {
  OBFUSCATION_META,
  validateBridgeLine,
  type BridgeRelay,
  type CipherSuite,
  type ObfuscationProtocol,
  type TunnelSettings,
} from '../core/vpnEngine';

interface BridgesSecurityViewProps {
  settings: TunnelSettings;
  bridges: BridgeRelay[];
  activeBridgeId: string;
  onUpdateSettings: (patch: Partial<TunnelSettings>) => void;
  onSelectBridge: (bridge: BridgeRelay) => void;
  onAddCustomBridge: (bridge: BridgeRelay) => void;
  onRemoveCustomBridge: (id: string) => void;
  onWipeSession: () => void;
}

const PROTOCOLS: ObfuscationProtocol[] = [
  'none',
  'amneziawg',
  'obfs4',
  'shadowsocks2022',
  'webtunnel',
];

const CIPHER_OPTIONS: { id: CipherSuite; title: string; detail: string }[] = [
  {
    id: 'chacha20-x25519',
    title: 'ChaCha20-Poly1305 + X25519',
    detail: 'WireGuard authenticated encryption. A real native tunnel and provisioned peer are required; this web UI does not activate it.',
  },
  {
    id: 'double-chacha20-aes256gcm',
    title: 'Two-node Multi-Hop (requires provisioned relays)',
    detail: 'Two separately provisioned relay hops and routing rules are required. The current UI selection is not a live double VPN.',
  },
  {
    id: 'pq-kyber-chacha20',
    title: 'Post-Quantum Hybrid (Rosenpass / ML-KEM)',
    detail: 'Requires a compatible hybrid key-exchange service on both peers. A random pre-shared key alone is not post-quantum.',
  },
];

export function BridgesSecurityView({
  settings,
  bridges,
  activeBridgeId,
  onUpdateSettings,
  onSelectBridge,
  onAddCustomBridge,
  onRemoveCustomBridge,
  onWipeSession,
}: BridgesSecurityViewProps) {
  const [bridgeInput, setBridgeInput] = useState('');
  const [bridgeError, setBridgeError] = useState<string | null>(null);
  const [splitAppInput, setSplitAppInput] = useState('');
  const [copiedId, setCopiedId] = useState<string | null>(null);

  const handleBridgeSubmit = (e: FormEvent) => {
    e.preventDefault();
    const result = validateBridgeLine(bridgeInput);
    if (!result.valid || !result.protocol || !result.endpoint) {
      setBridgeError(result.error ?? 'Invalid bridge line.');
      return;
    }

    const newBridge: BridgeRelay = {
      id: `custom-${Date.now()}`,
      label: `Custom ${OBFUSCATION_META[result.protocol].shortLabel} Bridge`,
      protocol: result.protocol,
      region: 'Custom Relay',
      endpoint: result.endpoint,
      fingerprint: 'CUSTOM-USER-SUPPLIED-BRIDGE',
      transportParams: bridgeInput.trim(),
      isCustom: true,
    };

    onAddCustomBridge(newBridge);
    setBridgeInput('');
    setBridgeError(null);
  };

  const handleAddSplitApp = (e: FormEvent) => {
    e.preventDefault();
    const trimmed = splitAppInput.trim();
    if (!trimmed) return;
    if (!settings.splitTunnelApps.includes(trimmed)) {
      onUpdateSettings({
        splitTunnelApps: [...settings.splitTunnelApps, trimmed],
      });
    }
    setSplitAppInput('');
  };

  const handleCopyBridgeLine = async (bridge: BridgeRelay) => {
    const line = `${bridge.protocol} ${bridge.endpoint} ${bridge.fingerprint} ${bridge.transportParams}`;
    try {
      await navigator.clipboard.writeText(line);
      setCopiedId(bridge.id);
      window.setTimeout(() => setCopiedId(null), 1600);
    } catch {
      setCopiedId(null);
    }
  };

  return (
    <div className="space-y-6">
      {/* Obfuscation Transport Protocol */}
      <SecurityArchitecturePanel />
      <section className="rounded-xl border border-slate-200 bg-white p-6 dark:border-slate-800 dark:bg-slate-900">
        <h1 className="text-xl font-semibold text-slate-900 dark:text-slate-100">
          Obfuscated Bridges & Firewall Bypass
        </h1>
        <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
          Select a transport preview. A compatible live bridge service must be provisioned before any obfuscation can work.
        </p>

        <div className="mt-5 divide-y divide-slate-100 border-t border-slate-100 dark:divide-slate-800 dark:border-slate-800">
          {PROTOCOLS.map((proto) => {
            const meta = OBFUSCATION_META[proto];
            const selected = settings.obfuscation === proto;

            return (
              <button
                key={proto}
                type="button"
                onClick={() => onUpdateSettings({ obfuscation: proto })}
                aria-pressed={selected}
                className={`flex w-full flex-col gap-2 py-3.5 text-left transition-colors sm:flex-row sm:items-center sm:justify-between ${
                  selected
                    ? 'bg-emerald-50/40 px-3 -mx-3 rounded-lg dark:bg-emerald-950/20'
                    : 'hover:bg-slate-50/70 px-3 -mx-3 rounded-lg dark:hover:bg-slate-800/40'
                }`}
              >
                <div className="min-w-0">
                  <div className="flex items-center gap-2.5">
                    <span
                      className={`h-2.5 w-2.5 shrink-0 rounded-full border ${
                        selected
                          ? 'border-emerald-600 bg-emerald-600 dark:border-emerald-400 dark:bg-emerald-400'
                          : 'border-slate-300 bg-transparent dark:border-slate-600'
                      }`}
                    />
                    <span className="text-sm font-semibold text-slate-900 dark:text-slate-100">
                      {meta.name}
                    </span>
                    <span className="font-mono text-xs text-slate-500 tabular-nums dark:text-slate-400">
                      · +{meta.overheadMs} ms
                    </span>
                  </div>
                  <p className="mt-1 pl-5 text-xs text-slate-500 dark:text-slate-400">
                    {meta.summary}
                  </p>
                </div>
                <span
                  className={`pl-5 text-xs font-medium whitespace-nowrap shrink-0 sm:pl-0 ${
                    selected ? 'text-emerald-700 dark:text-emerald-400' : 'text-slate-400 dark:text-slate-500'
                  }`}
                >
                  {selected ? 'Active Transport' : 'Select'}
                </span>
              </button>
            );
          })}
        </div>
      </section>

      {/* Bridge Relays & Custom Bridge Line */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <section className="rounded-xl border border-slate-200 bg-white p-6 lg:col-span-7 dark:border-slate-800 dark:bg-slate-900">
          <h2 className="text-base font-semibold text-slate-900 dark:text-slate-100">
            Stealth Bridge Relays
          </h2>
          <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
            These are sample bridge definitions for the interface only. No relay endpoint or transport service has been provisioned or verified.
          </p>

          <div className="mt-4 divide-y divide-slate-100 dark:divide-slate-800">
            {bridges.map((bridge) => {
              const isSelected = activeBridgeId === bridge.id;
              return (
                <div
                  key={bridge.id}
                  className="flex flex-col gap-3 py-3.5 sm:flex-row sm:items-center sm:justify-between"
                >
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <span className="text-sm font-medium text-slate-900 dark:text-slate-100">
                        {bridge.label}
                      </span>
                      <span className="text-xs text-slate-500 dark:text-slate-400">
                        · {OBFUSCATION_META[bridge.protocol].shortLabel}
                      </span>
                    </div>
                    <p className="mt-0.5 truncate font-mono text-xs text-slate-500 dark:text-slate-400">
                      {bridge.endpoint} · {bridge.region}
                    </p>
                  </div>

                  <div className="flex items-center gap-2 shrink-0">
                    <button
                      type="button"
                      onClick={() => handleCopyBridgeLine(bridge)}
                      aria-label={`Copy bridge line for ${bridge.label}`}
                      className="inline-flex min-h-[36px] items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs text-slate-600 hover:bg-slate-50 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
                    >
                      {copiedId === bridge.id ? (
                        <Check className="h-3.5 w-3.5 text-emerald-600" />
                      ) : (
                        <Copy className="h-3.5 w-3.5" />
                      )}
                      Copy
                    </button>

                    {bridge.isCustom && (
                      <button
                        type="button"
                        onClick={() => onRemoveCustomBridge(bridge.id)}
                        aria-label={`Remove ${bridge.label}`}
                        className="inline-flex min-h-[36px] items-center rounded-lg border border-slate-200 p-2 text-slate-500 hover:border-red-200 hover:text-red-600 dark:border-slate-700 dark:text-slate-400"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    )}

                    <button
                      type="button"
                      onClick={() => onSelectBridge(bridge)}
                      className={`min-h-[36px] rounded-lg px-3 py-1.5 text-xs font-medium transition-colors whitespace-nowrap ${
                        isSelected
                          ? 'bg-emerald-600 text-white dark:bg-emerald-500 dark:text-slate-950'
                          : 'border border-slate-200 bg-white text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200'
                      }`}
                    >
                      {isSelected ? 'Selected' : 'Use Bridge'}
                    </button>
                  </div>
                </div>
              );
            })}
          </div>

          <form onSubmit={handleBridgeSubmit} className="mt-5 border-t border-slate-100 pt-4 dark:border-slate-800">
            <label
              htmlFor="custom-bridge-input"
              className="block text-xs font-medium text-slate-700 dark:text-slate-300"
            >
              Import Private Bridge Line (obfs4, webtunnel, amneziawg, or ss://)
            </label>
            <div className="mt-2 flex flex-col gap-2 sm:flex-row">
              <input
                id="custom-bridge-input"
                type="text"
                value={bridgeInput}
                onChange={(e) => {
                  setBridgeInput(e.target.value);
                  if (bridgeError) setBridgeError(null);
                }}
                placeholder="obfs4 198.51.100.42:443 FINGERPRINT cert=... iat-mode=0"
                className="min-h-[40px] flex-1 rounded-lg border border-slate-200 bg-white px-3 font-mono text-xs text-slate-900 placeholder:text-slate-400 focus:border-blue-600 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
              />
              <button
                type="submit"
                className="inline-flex min-h-[40px] items-center justify-center gap-1.5 rounded-lg bg-slate-900 px-4 py-2 text-xs font-medium text-white hover:bg-slate-800 whitespace-nowrap shrink-0 dark:bg-slate-100 dark:text-slate-950 dark:hover:bg-slate-200"
              >
                <Plus className="h-3.5 w-3.5" />
                Add Bridge
              </button>
            </div>
            {bridgeError && (
              <p role="alert" className="mt-1.5 text-xs font-medium text-red-600 dark:text-red-400">
                {bridgeError}
              </p>
            )}
          </form>
        </section>

        {/* Cipher Suite, Split Tunnel & Zero-Logs Guarantee */}
        <section className="space-y-6 lg:col-span-5">
          <div className="rounded-xl border border-slate-200 bg-white p-6 dark:border-slate-800 dark:bg-slate-900">
            <h2 className="text-base font-semibold text-slate-900 dark:text-slate-100">
              Encryption Cipher Suite
            </h2>
            <div className="mt-3 divide-y divide-slate-100 border-t border-slate-100 dark:divide-slate-800 dark:border-slate-800">
              {CIPHER_OPTIONS.map((option) => {
                const active = settings.cipherSuite === option.id;
                return (
                  <button
                    key={option.id}
                    type="button"
                    aria-pressed={active}
                    onClick={() =>
                      onUpdateSettings({
                        cipherSuite: option.id,
                        doubleEncryption:
                          option.id === 'double-chacha20-aes256gcm'
                            ? true
                            : settings.doubleEncryption,
                      })
                    }
                    className={`flex w-full items-start gap-3 py-3 text-left transition-colors ${
                      active
                        ? 'bg-blue-50/40 px-2.5 -mx-2.5 rounded-lg dark:bg-blue-950/20'
                        : 'hover:bg-slate-50/70 px-2.5 -mx-2.5 rounded-lg dark:hover:bg-slate-800/40'
                    }`}
                  >
                    <span
                      className={`mt-1 h-2.5 w-2.5 shrink-0 rounded-full border ${
                        active
                          ? 'border-blue-600 bg-blue-600 dark:border-blue-400 dark:bg-blue-400'
                          : 'border-slate-300 bg-transparent dark:border-slate-600'
                      }`}
                    />
                    <span className="min-w-0">
                      <span className="block text-xs font-semibold text-slate-900 dark:text-slate-100">
                        {option.title}
                      </span>
                      <span className="mt-0.5 block text-xs text-slate-500 dark:text-slate-400">
                        {option.detail}
                      </span>
                    </span>
                  </button>
                );
              })}
            </div>
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-6 dark:border-slate-800 dark:bg-slate-900">
            <div className="flex items-center gap-2">
              <ShieldCheck className="h-4 w-4 text-emerald-600 dark:text-emerald-400" />
              <h2 className="text-base font-semibold text-slate-900 dark:text-slate-100">
                Session Hygiene & Split Tunnel
              </h2>
            </div>
            <p className="mt-1 text-xs leading-relaxed text-slate-500 dark:text-slate-400">
              This browser UI does not collect traffic logs itself, but it cannot verify whether a deployed server stores logs or uses RAM-only storage.
            </p>

            <form onSubmit={handleAddSplitApp} className="mt-4 flex gap-2">
              <label htmlFor="split-tunnel-input" className="sr-only">
                Add split-tunnel local subnet or app
              </label>
              <input
                id="split-tunnel-input"
                type="text"
                value={splitAppInput}
                onChange={(e) => setSplitAppInput(e.target.value)}
                placeholder="Bypass app or LAN subnet (e.g. 192.168.1.0/24)"
                className="min-h-[38px] flex-1 rounded-lg border border-slate-200 bg-white px-3 text-xs text-slate-900 placeholder:text-slate-400 focus:border-blue-600 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
              />
              <button
                type="submit"
                className="min-h-[38px] rounded-lg border border-slate-200 bg-white px-3 text-xs font-medium text-slate-700 hover:bg-slate-50 whitespace-nowrap dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
              >
                Exclude
              </button>
            </form>

            {settings.splitTunnelApps.length > 0 && (
              <ul className="mt-3 divide-y divide-slate-100 border-t border-slate-100 dark:divide-slate-800 dark:border-slate-800">
                {settings.splitTunnelApps.map((item) => (
                  <li key={item} className="flex items-center justify-between py-2 text-xs">
                    <span className="font-mono text-slate-700 dark:text-slate-300">{item}</span>
                    <button
                      type="button"
                      onClick={() =>
                        onUpdateSettings({
                          splitTunnelApps: settings.splitTunnelApps.filter((x) => x !== item),
                        })
                      }
                      aria-label={`Remove ${item} from split tunnel`}
                      className="text-slate-400 hover:text-red-600"
                    >
                      Remove
                    </button>
                  </li>
                ))}
              </ul>
            )}

            <button
              type="button"
              onClick={onWipeSession}
              className="mt-4 w-full min-h-[40px] rounded-lg border border-slate-200 px-4 py-2 text-xs font-medium text-slate-700 hover:border-red-200 hover:bg-red-50 hover:text-red-700 dark:border-slate-700 dark:text-slate-300 dark:hover:border-red-900 dark:hover:bg-red-950/30 dark:hover:text-red-400"
            >
              Purge Ephemeral Keys & Disconnect
            </button>
          </div>
        </section>
      </div>
    </div>
  );
}
