import { AlertTriangle, CheckCircle2, CircleSlash, Server, Shield, Smartphone } from 'lucide-react';
import { DEPLOYMENT_STATUS } from '../core/deploymentStatus';

type Status = 'ready' | 'required' | 'unavailable';
interface Control { title: string; detail: string; status: Status; }

const statusLabel: Record<Status, string> = {
  ready: 'Implemented in this layer',
  required: 'Deployment required',
  unavailable: 'Not configured',
};

const clientControls: Control[] = [
  { title: 'WireGuard · ChaCha20-Poly1305 / X25519', detail: 'WireGuard supplies authenticated encryption and a Noise-based handshake when connected to a real, provisioned peer. This browser UI does not establish that tunnel.', status: 'required' },
  { title: 'AES-256-GCM', detail: 'A supported OpenVPN data-channel cipher option, not an extra encryption layer automatically stacked on top of WireGuard.', status: 'required' },
  { title: 'Perfect Forward Secrecy', detail: 'WireGuard performs fresh ephemeral handshakes. It becomes effective only when the real native tunnel and peer are operating.', status: 'required' },
  { title: 'Post-Quantum · Rosenpass / ML-KEM', detail: 'Not enabled. A random WireGuard PSK alone is not post-quantum key exchange; both ends need a compatible hybrid exchange and key lifecycle.', status: DEPLOYMENT_STATUS.postQuantumKeyExchangeConfigured ? 'ready' : 'unavailable' },
];

const networkControls: Control[] = [
  { title: 'System-level kill switch', detail: 'Must be enforced by Android Always-on VPN / Block without VPN, or native OS firewall rules. A web page cannot block all device traffic.', status: DEPLOYMENT_STATUS.systemKillSwitchEnforced ? 'ready' : 'required' },
  { title: 'DNS and IPv6 leak protection', detail: 'Requires full-tunnel routes, controlled resolvers, IPv6 policy and OS firewall rules, followed by leak testing on every supported OS.', status: DEPLOYMENT_STATUS.dnsLeakProtectionVerified ? 'ready' : 'required' },
  { title: 'Two-node Multi-Hop', detail: 'Needs two real relays, separate peer credentials, forwarding policy and verified routing. Selecting two countries in the UI is not a working double VPN.', status: DEPLOYMENT_STATUS.multiHopRoutingConfigured ? 'ready' : 'required' },
  { title: 'API certificate pinning', detail: 'Native clients can pin a carefully rotated SPKI/public-key identity. Browser JavaScript cannot override the browser TLS trust store; use HTTPS, HSTS and secure response headers for this web UI.', status: DEPLOYMENT_STATUS.apiCertificatePinningConfigured ? 'ready' : 'required' },
  { title: 'Root / jailbreak and anti-tamper', detail: 'R8/obfuscation, Play Integrity or equivalent attestation and root-risk checks require native Android/iOS builds. They raise attack cost but cannot make reverse engineering impossible.', status: DEPLOYMENT_STATUS.nativeAntiTamperConfigured ? 'ready' : 'required' },
];

const serverControls: Control[] = [
  { title: 'RAM-only / diskless nodes', detail: 'Requires a signed immutable boot image, tmpfs runtime state, disabled swap/core dumps, controlled crash reporting and verified reboot wiping.', status: DEPLOYMENT_STATUS.serverRamOnlyVerified ? 'ready' : 'required' },
  { title: 'DDoS protection', detail: 'Requires upstream provider scrubbing plus rate limits, firewall policy and capacity planning. Host firewall rules alone cannot stop volumetric attacks.', status: DEPLOYMENT_STATUS.ddosProtectionVerified ? 'ready' : 'required' },
  { title: 'Hardened Linux kernel and services', detail: 'Requires timely kernel updates, minimal packages, least-privilege services, SSH key-only access, nftables, AppArmor/SELinux and monitored change control.', status: DEPLOYMENT_STATUS.serverHardeningVerified ? 'ready' : 'required' },
];

function ControlRow({ item }: { item: Control }) {
  const Icon = item.status === 'ready' ? CheckCircle2 : item.status === 'required' ? AlertTriangle : CircleSlash;
  const tone = item.status === 'ready' ? 'text-emerald-600 dark:text-emerald-400' : item.status === 'required' ? 'text-amber-600 dark:text-amber-400' : 'text-slate-500 dark:text-slate-400';
  return (
    <div className="flex gap-3 border-b border-slate-100 py-3 last:border-b-0 dark:border-slate-800">
      <Icon className={`mt-0.5 h-4 w-4 shrink-0 ${tone}`} />
      <div className="min-w-0">
        <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
          <p className="text-sm font-semibold text-slate-900 dark:text-slate-100">{item.title}</p>
          <span className={`text-[10px] font-semibold uppercase tracking-wide ${tone}`}>{statusLabel[item.status]}</span>
        </div>
        <p className="mt-1 text-xs leading-relaxed text-slate-500 dark:text-slate-400">{item.detail}</p>
      </div>
    </div>
  );
}

function ControlGroup({ title, icon: Icon, items }: { title: string; icon: typeof Shield; items: Control[] }) {
  return (
    <section className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
      <div className="mb-2 flex items-center gap-2">
        <Icon className="h-4 w-4 text-slate-600 dark:text-slate-300" />
        <h3 className="text-sm font-semibold text-slate-900 dark:text-slate-100">{title}</h3>
      </div>
      {items.map((item) => <ControlRow key={item.title} item={item} />)}
    </section>
  );
}

export function SecurityArchitecturePanel() {
  const backendReady = DEPLOYMENT_STATUS.vpnBackendConfigured && DEPLOYMENT_STATUS.serverRegistryProvisioned;
  return (
    <section className="space-y-4">
      <div className="rounded-xl border border-amber-300 bg-amber-50 p-5 dark:border-amber-900/70 dark:bg-amber-950/20">
        <div className="flex items-start gap-3">
          <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-amber-700 dark:text-amber-400" />
          <div>
            <h2 className="text-base font-bold text-amber-950 dark:text-amber-200">Production security is not yet enabled</h2>
            <p className="mt-1 text-sm leading-relaxed text-amber-900 dark:text-amber-100">
              This repository now includes a Go node-management API, Linux two-hop/Rosenpass deployment templates, and a native Android WireGuard client. They are source foundations only: no production Entry/Exit servers, provider DDoS protection, verified RAM-only OS image, signed Android release or live peer fleet has been deployed or independently tested. Do not use sample profiles for sensitive traffic.
            </p>
            <p className="mt-2 text-xs font-semibold text-amber-900 dark:text-amber-200">
              Connection backend: {backendReady ? 'Provisioned' : 'Not configured'} · Server registry: {DEPLOYMENT_STATUS.serverRegistryProvisioned ? 'Verified' : 'Sample data'}
            </p>
          </div>
        </div>
      </div>
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
        <ControlGroup title="Cryptography and key exchange" icon={Shield} items={clientControls} />
        <ControlGroup title="Network and device protection" icon={Smartphone} items={networkControls} />
      </div>
      <ControlGroup title="VPN server and infrastructure controls" icon={Server} items={serverControls} />
    </section>
  );
}
