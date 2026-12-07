import { AlertTriangle, CheckCircle2, CircleSlash, Server, Shield, Smartphone } from 'lucide-react';
import { DEPLOYMENT_STATUS } from '../core/deploymentStatus';

type Status = 'ready' | 'required' | 'unavailable';
interface Control { title: string; detail: string; status: Status; }

const statusLabel: Record<Status, string> = {
  ready: 'Source included',
  required: 'Deployment / testing required',
  unavailable: 'Not configured',
};

const clientControls: Control[] = [
  { title: 'WireGuard · ChaCha20-Poly1305 / X25519', detail: 'Native Android client uses the official WireGuard tunnel library; the Go API enrolls device public keys. Real Entry/Exit hosts, peer keys, signed APK and physical-device validation are still required.', status: 'required' },
  { title: 'AES-256-GCM · local profile storage', detail: 'Android private keys and imported tunnel profiles are encrypted at rest with Android Keystore AES-256-GCM. This is storage encryption only; WireGuard traffic uses ChaCha20-Poly1305 and AES-GCM is not an extra packet-encryption layer.', status: 'ready' },
  { title: 'Perfect Forward Secrecy', detail: 'The native WireGuard client and server interfaces are the selected data plane. Fresh handshakes/PFS still require real peers, rekeying and capture/rotation tests on the deployed nodes.', status: 'required' },
  { title: 'Post-Quantum · Rosenpass', detail: 'Entry/Exit Rosenpass systemd and key-rotation templates are included, and the node API checks for an installed Exit PSK and fresh handshake. Both real nodes still need verified Rosenpass binaries, peer keys and exchange tests. The Android-to-Entry hop is not post-quantum.', status: DEPLOYMENT_STATUS.postQuantumKeyExchangeConfigured ? 'ready' : 'required' },
];

const networkControls: Control[] = [
  { title: 'System-level kill switch', detail: 'Android client checks the system Always-on VPN and Block connections without VPN state before connecting; the user must enable both in Android settings. Linux Entry drop-on-exit-failure firewall policy is included. OS/device failover testing remains.', status: DEPLOYMENT_STATUS.systemKillSwitchEnforced ? 'ready' : 'required' },
  { title: 'DNS and IPv6 leak protection', detail: 'Private Unbound resolver and full IPv4 client route templates are included. IPv6 is not provisioned as a service route; firewall policy and real-device DNS/IPv6/WebRTC leak tests must pass before this is marked verified.', status: DEPLOYMENT_STATUS.dnsLeakProtectionVerified ? 'ready' : 'required' },
  { title: 'Two-node Multi-Hop', detail: 'Entry/Exit WireGuard templates, source-policy routing, client-subnet nftables anti-fallback rules, Exit NAT and Rosenpass peer exchange are in the repository. Two live servers and end-to-end packet/failover tests are not deployed yet.', status: DEPLOYMENT_STATUS.multiHopRoutingConfigured ? 'ready' : 'required' },
  { title: 'API certificate pinning', detail: 'Not implemented: the native client currently imports an operator-delivered enrollment profile and does not call a public API. The node management API is loopback-only for SSH/private management; pinning is required before adding a remote client API.', status: DEPLOYMENT_STATUS.apiCertificatePinningConfigured ? 'ready' : 'unavailable' },
  { title: 'Root / jailbreak and anti-tamper', detail: 'Android release R8/minification rules and advisory root/debugger/test-key checks are included. Play Integrity attestation, jailbreak-specific iOS controls and anti-tamper policy are still required; detection is never unbypassable.', status: DEPLOYMENT_STATUS.nativeAntiTamperConfigured ? 'ready' : 'required' },
];

const serverControls: Control[] = [
  { title: 'RAM-only / diskless nodes', detail: 'A tmpfs runtime preparation script, volatile journald setup, swap/core-dump controls and boot ordering are included. The root filesystem is not diskless; signed immutable boot and provider/storage audits are still required.', status: DEPLOYMENT_STATUS.serverRamOnlyVerified ? 'ready' : 'required' },
  { title: 'DDoS protection', detail: 'Requires upstream provider scrubbing plus rate limits, firewall policy and capacity planning. Host firewall rules alone cannot stop volumetric attacks.', status: DEPLOYMENT_STATUS.ddosProtectionVerified ? 'ready' : 'required' },
  { title: 'Hardened Linux kernel and services', detail: 'A reviewed sysctl example, restricted systemd units, loopback-only management API and nftables deployment scripts are included. Apply on real hosts, retain console recovery and audit SSH, AppArmor/SELinux, updates and monitoring.', status: DEPLOYMENT_STATUS.serverHardeningVerified ? 'ready' : 'required' },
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
              Connection backend: {backendReady ? 'Provisioned' : 'Not configured'} · Server registry: {DEPLOYMENT_STATUS.serverRegistryProvisioned ? 'Verified' : 'No verified gateways'}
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
