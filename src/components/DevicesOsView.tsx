import { Check, Copy, Download, Laptop, RefreshCw, Router, Smartphone, Terminal } from 'lucide-react';
import QRCode from 'qrcode';
import { useEffect, useMemo, useState } from 'react';
import type { KeyMaterial } from '../core/crypto';
import { DEPLOYMENT_STATUS } from '../core/deploymentStatus';
import type { VpnServer } from '../core/servers';
import {
  buildOpenVpnBridgeConfig,
  buildWireGuardConfig,
  getOsIntegrationGuide,
  type BridgeRelay,
  type TargetOS,
  type TunnelSettings,
} from '../core/vpnEngine';

interface DevicesOsViewProps {
  entryServer: VpnServer;
  exitServer: VpnServer;
  settings: TunnelSettings;
  keys: KeyMaterial;
  activeBridge?: BridgeRelay;
  isRotatingKeys: boolean;
  onRotateKeys: () => void;
}

const OS_TABS: { id: TargetOS; label: string }[] = [
  { id: 'macos', label: 'macOS' },
  { id: 'windows', label: 'Windows' },
  { id: 'linux', label: 'Linux' },
  { id: 'ios', label: 'iOS' },
  { id: 'android', label: 'Android' },
  { id: 'router', label: 'Router' },
];

export function DevicesOsView({
  entryServer,
  exitServer,
  settings,
  keys,
  activeBridge,
  isRotatingKeys,
  onRotateKeys,
}: DevicesOsViewProps) {
  const [selectedOs, setSelectedOs] = useState<TargetOS>('macos');
  const [format, setFormat] = useState<'wireguard' | 'openvpn'>('wireguard');
  const [qrDataUrl, setQrDataUrl] = useState<string>('');
  const [copiedConfig, setCopiedConfig] = useState(false);
  const [copiedCmd, setCopiedCmd] = useState(false);

  const fileName = useMemo(() => {
    const prefix = settings.doubleEncryption
      ? `veyl-${entryServer.countryCode.toLowerCase()}-${exitServer.countryCode.toLowerCase()}`
      : `veyl-${exitServer.countryCode.toLowerCase()}`;
    return format === 'wireguard' ? `${prefix}.conf` : `${prefix}-bridge.ovpn`;
  }, [entryServer.countryCode, exitServer.countryCode, format, settings.doubleEncryption]);

  const configText = useMemo(() => {
    if (!DEPLOYMENT_STATUS.serverRegistryProvisioned || !keys.privateKey || !keys.publicKey || !keys.preSharedKey) return '';
    if (format === 'wireguard') {
      return buildWireGuardConfig({
        entryServer,
        exitServer,
        settings,
        keys,
        activeBridge,
      });
    }
    return buildOpenVpnBridgeConfig({
      entryServer,
      exitServer,
      settings,
      activeBridge,
    });
  }, [activeBridge, entryServer, exitServer, format, keys, settings]);

  const guide = useMemo(() => getOsIntegrationGuide(selectedOs, fileName), [selectedOs, fileName]);

  useEffect(() => {
    if (!configText) {
      setQrDataUrl('');
      return;
    }
    let active = true;
    QRCode.toDataURL(configText, {
      margin: 2,
      width: 220,
      errorCorrectionLevel: 'M',
      color: {
        dark: '#0B1220',
        light: '#FFFFFF',
      },
    })
      .then((url) => {
        if (active) setQrDataUrl(url);
      })
      .catch(() => {
        if (active) setQrDataUrl('');
      });

    return () => {
      active = false;
    };
  }, [configText]);

  const handleDownload = () => {
    if (!configText) return;
    const blob = new Blob([configText], { type: 'text/plain;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = fileName;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  };

  const handleCopyConfig = async () => {
    if (!configText) return;
    try {
      await navigator.clipboard.writeText(configText);
      setCopiedConfig(true);
      window.setTimeout(() => setCopiedConfig(false), 1600);
    } catch {
      setCopiedConfig(false);
    }
  };

  const handleCopyCommand = async () => {
    try {
      await navigator.clipboard.writeText(guide.connectCommand);
      setCopiedCmd(true);
      window.setTimeout(() => setCopiedCmd(false), 1600);
    } catch {
      setCopiedCmd(false);
    }
  };

  const OsIcon =
    selectedOs === 'ios' || selectedOs === 'android'
      ? Smartphone
      : selectedOs === 'router'
        ? Router
        : selectedOs === 'linux'
          ? Terminal
          : Laptop;

  return (
    <div className="space-y-6">
      <section className="rounded-xl border border-slate-200 bg-white p-6 dark:border-slate-800 dark:bg-slate-900">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
          <div>
            <h1 className="text-xl font-semibold text-slate-900 dark:text-slate-100">
              Cross-Platform Device Integration
            </h1>
            <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
              Prepare a profile preview. Export is locked until real VPN servers and authenticated peer credentials are provisioned.
            </p>
          </div>

          <div className="flex items-center gap-1 rounded-lg bg-slate-100 p-1 self-start dark:bg-slate-800">
            <button
              type="button"
              onClick={() => setFormat('wireguard')}
              className={`rounded-md px-3 py-1.5 text-xs font-medium transition-colors whitespace-nowrap shrink-0 ${
                format === 'wireguard'
                  ? 'bg-white text-slate-900 shadow-xs dark:bg-slate-900 dark:text-slate-100'
                  : 'text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-slate-100'
              }`}
            >
              WireGuard / AmneziaWG
            </button>
            <button
              type="button"
              onClick={() => setFormat('openvpn')}
              className={`rounded-md px-3 py-1.5 text-xs font-medium transition-colors whitespace-nowrap shrink-0 ${
                format === 'openvpn'
                  ? 'bg-white text-slate-900 shadow-xs dark:bg-slate-900 dark:text-slate-100'
                  : 'text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-slate-100'
              }`}
            >
              OpenVPN + obfs4 Bridge
            </button>
          </div>
        </div>

        {/* OS Tabs */}
        <div
          role="tablist"
          aria-label="Select Operating System"
          className="mt-5 flex flex-wrap items-center gap-1 rounded-lg bg-slate-100 p-1 dark:bg-slate-800"
        >
          {OS_TABS.map((os) => (
            <button
              key={os.id}
              type="button"
              role="tab"
              aria-selected={selectedOs === os.id}
              onClick={() => setSelectedOs(os.id)}
              className={`flex-1 rounded-md px-3 py-2 text-xs font-medium transition-colors whitespace-nowrap shrink-0 ${
                selectedOs === os.id
                  ? 'bg-white text-slate-900 shadow-xs dark:bg-slate-900 dark:text-slate-100'
                  : 'text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-slate-100'
              }`}
            >
              {os.label}
            </button>
          ))}
        </div>
      </section>

      {/* OS Setup + Cryptographic Config Preview */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <section className="flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-6 lg:col-span-5 dark:border-slate-800 dark:bg-slate-900">
          <div>
            <div className="flex items-center gap-2.5">
              <OsIcon className="h-5 w-5 text-slate-700 dark:text-slate-300" />
              <div>
                <h2 className="text-base font-semibold text-slate-900 dark:text-slate-100">
                  {guide.name} Setup
                </h2>
                <p className="text-xs text-slate-500 dark:text-slate-400">{guide.tagline}</p>
              </div>
            </div>

            <div className="mt-5 space-y-3">
              <div>
                <p className="text-xs font-medium text-slate-500 dark:text-slate-400">Recommended Client</p>
                <p className="mt-0.5 text-sm font-medium text-slate-900 dark:text-slate-100">
                  {guide.clientApp}
                </p>
              </div>

              <div>
                <p className="text-xs font-medium text-slate-500 dark:text-slate-400">Install Command / Source</p>
                <pre className="mt-1 overflow-x-auto rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 font-mono text-xs text-slate-800 dark:border-slate-800 dark:bg-slate-950 dark:text-slate-200">
                  {guide.installCommand}
                </pre>
              </div>

              <div>
                <div className="flex items-center justify-between">
                  <p className="text-xs font-medium text-slate-500 dark:text-slate-400">Activation</p>
                  <button
                    type="button"
                    onClick={handleCopyCommand}
                    className="inline-flex items-center gap-1 text-xs font-medium text-blue-600 hover:underline dark:text-blue-400"
                  >
                    {copiedCmd ? <Check className="h-3 w-3" /> : <Copy className="h-3 w-3" />}
                    {copiedCmd ? 'Copied' : 'Copy Command'}
                  </button>
                </div>
                <pre className="mt-1 overflow-x-auto rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 font-mono text-xs text-slate-800 dark:border-slate-800 dark:bg-slate-950 dark:text-slate-200">
                  {guide.connectCommand}
                </pre>
              </div>

              <ol className="mt-4 list-decimal space-y-2 pl-4 text-xs leading-relaxed text-slate-600 dark:text-slate-400">
                {guide.steps.map((step) => (
                  <li key={step}>{step}</li>
                ))}
              </ol>
            </div>
          </div>

          {/* Mobile Scannable QR Code */}
          <div className="mt-6 border-t border-slate-100 pt-5 dark:border-slate-800">
            <div className="flex items-center justify-between gap-4">
              <div>
                <p className="text-xs font-semibold text-slate-900 dark:text-slate-100">
                  Mobile QR Import (deployment locked)
                </p>
                <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
                  {guide.supportsQr
                    ? 'A QR profile will be available after production server credentials are provisioned.'
                    : 'QR pairing is disabled until a real VPN backend is deployed.'}
                </p>
              </div>
              {qrDataUrl && (
                <div
                  data-testid="qr-code-container"
                  className="shrink-0 rounded-lg border border-slate-200 bg-white p-2"
                >
                  <img
                    src={qrDataUrl}
                    alt={`QR configuration code for ${fileName}`}
                    width={96}
                    height={96}
                    referrerPolicy="no-referrer"
                    className="h-24 w-24"
                  />
                </div>
              )}
            </div>
          </div>
        </section>

        {/* VPN Profile Export (deployment locked) */}
        <section className="flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-6 lg:col-span-7 dark:border-slate-800 dark:bg-slate-900">
          <div>
            <div className="flex flex-col gap-3 border-b border-slate-100 pb-4 dark:border-slate-800">
              <div className="flex flex-wrap items-baseline justify-between gap-2">
                <h2 className="text-base font-semibold text-slate-900 dark:text-slate-100">
                  {fileName}
                </h2>
                <p className="font-mono text-xs text-slate-500 dark:text-slate-400">
                  {keys.algorithm}
                </p>
              </div>

              <div className="flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  onClick={onRotateKeys}
                  disabled={isRotatingKeys}
                  className="inline-flex min-h-[38px] items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 whitespace-nowrap dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
                >
                  <RefreshCw className={`h-3.5 w-3.5 ${isRotatingKeys ? 'animate-spin' : ''}`} />
                  Generate New Keypair
                </button>

                <button
                  type="button"
                  onClick={handleCopyConfig}
                  disabled={!configText}
                  className="inline-flex min-h-[38px] items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 whitespace-nowrap dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
                >
                  {copiedConfig ? <Check className="h-3.5 w-3.5 text-emerald-600" /> : <Copy className="h-3.5 w-3.5" />}
                  {copiedConfig ? 'Copied' : 'Copy'}
                </button>

                <button
                  type="button"
                  onClick={handleDownload}
                  disabled={!configText}
                  className="inline-flex min-h-[38px] items-center gap-1.5 rounded-lg bg-emerald-600 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-emerald-700 whitespace-nowrap dark:bg-emerald-500 dark:text-slate-950 dark:hover:bg-emerald-400"
                >
                  <Download className="h-3.5 w-3.5" />
                  Download Config
                </button>
              </div>
            </div>

            <pre
              data-testid="config-preview"
              className="mt-4 max-h-[380px] overflow-auto rounded-lg border border-slate-200 bg-slate-50 p-4 font-mono text-xs leading-relaxed text-slate-800 dark:border-slate-800 dark:bg-slate-950 dark:text-slate-200"
            >
              {configText || 'Profile export is locked: this repository contains sample server endpoints and synthetic public keys, not provisioned VPN peers.'}
            </pre>
          </div>

          <p className="mt-4 text-xs text-slate-500 dark:text-slate-400">
            Server profile export and QR import remain disabled until real endpoints, server public keys, and routing policies are provisioned and verified. Browser memory cleanup is best-effort, not a guaranteed secure erase.
          </p>
        </section>
      </div>
    </div>
  );
}
