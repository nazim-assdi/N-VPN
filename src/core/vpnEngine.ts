import type { KeyMaterial } from './crypto';
import { DEPLOYMENT_STATUS } from './deploymentStatus';
import type { VpnServer } from './servers';

export type ConnectionState = 'disconnected' | 'connecting' | 'connected';

export type ObfuscationProtocol =
  | 'none'
  | 'amneziawg'
  | 'obfs4'
  | 'shadowsocks2022'
  | 'webtunnel';

export type CipherSuite =
  | 'chacha20-x25519'
  | 'double-chacha20-aes256gcm'
  | 'pq-kyber-chacha20';

export type TargetOS = 'macos' | 'windows' | 'linux' | 'ios' | 'android' | 'router';

export interface BridgeRelay {
  id: string;
  label: string;
  protocol: Exclude<ObfuscationProtocol, 'none'>;
  region: string;
  endpoint: string;
  fingerprint: string;
  transportParams: string;
  isCustom?: boolean;
}

export interface TunnelSettings {
  doubleEncryption: boolean;
  obfuscation: ObfuscationProtocol;
  cipherSuite: CipherSuite;
  killSwitch: boolean;
  dnsLeakShield: boolean;
  ipv6Block: boolean;
  postQuantumPsk: boolean;
  splitTunnelApps: string[];
}

export interface TunnelSummary {
  effectiveLatencyMs: number;
  cipherLayers: string[];
  routeLabel: string;
  exitIp: string;
  dnsIp: string;
  transportLabel: string;
  mtu: number;
}

export const BUILTIN_BRIDGES: BridgeRelay[] = [
  {
    id: 'br-obfs4-zrh',
    label: 'Zurich Stealth Bridge 01',
    protocol: 'obfs4',
    region: 'Europe',
    endpoint: '185.213.154.72:443',
    fingerprint: 'A8F29C4D1E70B3A91C42D6F0E81294AB77C1D0E4',
    transportParams: 'cert=7kP9mN2qL5vR8wZ1yB4cD7fH0jM3nP6sU9xA2eG5kT8 cert-iat=0',
  },
  {
    id: 'br-webtunnel-sg',
    label: 'Singapore HTTPS WebTunnel',
    protocol: 'webtunnel',
    region: 'Asia-Pacific',
    endpoint: 'cdn-edge-sin.veyl.net:443',
    fingerprint: 'D1E90A44B2817C5F309A8E21B7654D3201FA98C7',
    transportParams: 'url=https://cdn-edge-sin.veyl.net/sync/v2/stream ver=tls1.3',
  },
  {
    id: 'br-awg-nrt',
    label: 'Tokyo AmneziaWG Scrambler',
    protocol: 'amneziawg',
    region: 'Asia-Pacific',
    endpoint: '45.76.212.104:443',
    fingerprint: 'F4C21B89E0321A7D6548C9B02E13F5A8D7C4E901',
    transportParams: 'Jc=6 Jmin=48 Jmax=960 S1=42 S2=88',
  },
  {
    id: 'br-ss2022-dxb',
    label: 'Dubai Shadowsocks-2022 Relay',
    protocol: 'shadowsocks2022',
    region: 'Middle East & Africa',
    endpoint: '185.203.118.41:8443',
    fingerprint: '9B41E7C2D05F3A8162E94C70A3D81F54B2E6C908',
    transportParams: 'method=2022-blake3-chacha20-poly1305',
  },
];

export const OBFUSCATION_META: Record<
  ObfuscationProtocol,
  { name: string; shortLabel: string; summary: string; overheadMs: number }
> = {
  none: {
    name: 'Direct WireGuard',
    shortLabel: 'Standard',
    summary: 'Direct WireGuard transport preview; this browser panel does not create a live tunnel.',
    overheadMs: 0,
  },
  amneziawg: {
    name: 'AmneziaWG (DPI Scramble)',
    shortLabel: 'AmneziaWG',
    summary: 'Requires a compatible AmneziaWG client and server build with matching parameters.',
    overheadMs: 4,
  },
  obfs4: {
    name: 'obfs4 Pluggable Bridge',
    shortLabel: 'obfs4',
    summary: 'Requires an obfs4 pluggable transport running on both the client and server; not provisioned here.',
    overheadMs: 11,
  },
  shadowsocks2022: {
    name: 'Shadowsocks-2022 AEAD',
    shortLabel: 'SS-2022',
    summary: 'Requires a provisioned Shadowsocks-2022 proxy and matching authenticated credentials.',
    overheadMs: 8,
  },
  webtunnel: {
    name: 'WebTunnel (HTTPS Mimicry)',
    shortLabel: 'WebTunnel',
    summary: 'Requires a provisioned WebTunnel service and its authenticated TLS endpoint.',
    overheadMs: 14,
  },
};

export function validateBridgeLine(input: string): {
  valid: boolean;
  protocol?: Exclude<ObfuscationProtocol, 'none'>;
  endpoint?: string;
  error?: string;
} {
  const trimmed = input.trim();
  if (!trimmed) {
    return { valid: false, error: 'Enter a bridge configuration line before adding.' };
  }

  const tokens = trimmed.split(/\s+/);
  const head = tokens[0].toLowerCase();

  if (head === 'obfs4') {
    const endpoint = tokens[1];
    if (!endpoint || !/^([a-zA-Z0-9.-]+):(\d{1,5})$/.test(endpoint)) {
      return { valid: false, error: 'obfs4 bridge requires a valid host:port endpoint.' };
    }
    return { valid: true, protocol: 'obfs4', endpoint };
  }

  if (head === 'webtunnel') {
    const endpoint = tokens[1];
    if (!endpoint || !/^([a-zA-Z0-9.-]+):(\d{1,5})$/.test(endpoint)) {
      return { valid: false, error: 'WebTunnel bridge requires a host:port endpoint.' };
    }
    return { valid: true, protocol: 'webtunnel', endpoint };
  }

  if (head.startsWith('ss://')) {
    const hostMatch = trimmed.match(/@([a-zA-Z0-9.-]+:\d{1,5})/);
    if (!hostMatch) {
      return { valid: false, error: 'Shadowsocks URI must include @host:port.' };
    }
    return { valid: true, protocol: 'shadowsocks2022', endpoint: hostMatch[1] };
  }

  if (head === 'amneziawg') {
    const endpoint = tokens[1];
    if (!endpoint || !/^([a-zA-Z0-9.-]+):(\d{1,5})$/.test(endpoint)) {
      return { valid: false, error: 'AmneziaWG bridge requires a host:port endpoint.' };
    }
    return { valid: true, protocol: 'amneziawg', endpoint };
  }

  return {
    valid: false,
    error: 'Supported formats start with obfs4, webtunnel, amneziawg, or ss://',
  };
}

export function formatDuration(totalSeconds: number): string {
  const safe = Math.max(0, Math.floor(totalSeconds));
  const hours = Math.floor(safe / 3600);
  const minutes = Math.floor((safe % 3600) / 60);
  const seconds = safe % 60;
  return [hours, minutes, seconds].map((v) => String(v).padStart(2, '0')).join(':');
}

export function deriveTunnelSummary(params: {
  entryServer: VpnServer;
  exitServer: VpnServer;
  settings: TunnelSettings;
  activeBridge?: BridgeRelay;
}): TunnelSummary {
  const { entryServer, exitServer, settings, activeBridge } = params;
  const obfsMeta = OBFUSCATION_META[settings.obfuscation];

  const baseLatency = settings.doubleEncryption
    ? entryServer.latencyMs + Math.round(exitServer.latencyMs * 0.85) + 9
    : exitServer.latencyMs;

  const effectiveLatencyMs = baseLatency + obfsMeta.overheadMs;

  const cipherLayers: string[] = [
    settings.cipherSuite === 'pq-kyber-chacha20'
      ? 'Post-quantum exchange selected (not configured; requires Rosenpass / ML-KEM on both peers)'
      : 'WireGuard ChaCha20-Poly1305 (requires a provisioned native peer)',
  ];
  if (settings.doubleEncryption) {
    cipherLayers.push('Multi-hop selected (not active until two relay gateways are provisioned)');
  }
  if (settings.obfuscation !== 'none') {
    cipherLayers.push(`Transport: ${obfsMeta.shortLabel} (requires a running bridge service)`);
  }

  const routeLabel = settings.doubleEncryption
    ? `${entryServer.city} (${entryServer.countryCode}) -> ${exitServer.city} (${exitServer.countryCode})`
    : `${exitServer.city}, ${exitServer.country}`;

  return {
    effectiveLatencyMs,
    cipherLayers,
    routeLabel,
    exitIp: 'Unavailable (sample server registry)',
    dnsIp: settings.dnsLeakShield ? 'DNS policy selected (not verified)' : 'System DNS (unverified)',
    transportLabel: obfsMeta.name,
    mtu: settings.obfuscation === 'none' ? 1420 : 1280,
  };
}

export function buildWireGuardConfig(params: {
  entryServer: VpnServer;
  exitServer: VpnServer;
  settings: TunnelSettings;
  keys: KeyMaterial;
  activeBridge?: BridgeRelay;
}): string {
  const { entryServer, exitServer, settings, keys, activeBridge } = params;
  if (!DEPLOYMENT_STATUS.vpnBackendConfigured || !DEPLOYMENT_STATUS.serverRegistryProvisioned) {
    throw new Error('Profile export is disabled until a production VPN backend and authenticated server registry are provisioned.');
  }
  if (settings.doubleEncryption) {
    throw new Error('Multi-hop profile export is disabled until two real relay peers and forwarding rules are provisioned.');
  }
  const primaryPeer = settings.doubleEncryption ? entryServer : exitServer;
  const mtu = settings.obfuscation === 'none' ? 1420 : 1280;
  const endpointPort = settings.obfuscation === 'none' ? primaryPeer.wgPort : primaryPeer.obfsPort;

  const lines: string[] = [
    `# PREVIEW ONLY — sample server registry; do not import as a production profile`,
    `# Route selection preview: ${settings.doubleEncryption ? `${entryServer.city} -> ${exitServer.city} (two-hop)` : `${exitServer.city} (single-hop)`}`,
    `# Obfuscation: ${OBFUSCATION_META[settings.obfuscation].name}`,
    ``,
    `[Interface]`,
    `PrivateKey = ${keys.privateKey}`,
    `Address = ${primaryPeer.virtualSubnet}`,
    `DNS = ${settings.dnsLeakShield ? '10.64.0.1' : '1.1.1.1'}`,
    `MTU = ${mtu}`,
  ];

  if (settings.obfuscation === 'amneziawg') {
    lines.push(
      `Jc = 6`,
      `Jmin = 48`,
      `Jmax = 960`,
      `S1 = 42`,
      `S2 = 88`,
      `H1 = 1928374651`,
      `H2 = 2837465192`,
      `H3 = 3746519283`,
      `H4 = 4152637485`,
    );
  }

  lines.push(
    ``,
    `[Peer]`,
    `PublicKey = ${primaryPeer.publicKey}`,
  );

  if (settings.postQuantumPsk || settings.doubleEncryption) {
    lines.push(`PresharedKey = ${keys.preSharedKey}`);
  }

  lines.push(
    `AllowedIPs = ${settings.ipv6Block ? '0.0.0.0/0' : '0.0.0.0/0, ::/0'}`,
    `Endpoint = ${activeBridge && settings.obfuscation !== 'none' ? activeBridge.endpoint : `${primaryPeer.endpointHost}:${endpointPort}`}`,
    `PersistentKeepalive = 25`,
  );

  if (settings.doubleEncryption) {
    lines.push(
      ``,
      `# Additional hop is not configured by a single-peer WireGuard profile`,
    );
  }

  return lines.join('\n');
}

export function buildOpenVpnBridgeConfig(params: {
  entryServer: VpnServer;
  exitServer: VpnServer;
  settings: TunnelSettings;
  activeBridge?: BridgeRelay;
}): string {
  const { entryServer, exitServer, settings, activeBridge } = params;
  if (!DEPLOYMENT_STATUS.vpnBackendConfigured || !DEPLOYMENT_STATUS.serverRegistryProvisioned) {
    throw new Error('OpenVPN profile export is disabled until production server endpoints, CA certificates and bridge credentials are provisioned.');
  }
  const target = settings.doubleEncryption ? entryServer : exitServer;
  const bridgeEndpoint = activeBridge ? activeBridge.endpoint : `${target.endpointHost}:${target.obfsPort}`;
  const [host, port] = bridgeEndpoint.split(':');

  const lines: string[] = [
    `# Veyl VPN Bridge Profile (${OBFUSCATION_META[settings.obfuscation].name})`,
    `client`,
    `dev tun`,
    `proto tcp-client`,
    `remote ${host} ${port || '443'}`,
    `resolv-retry infinite`,
    `nobind`,
    `persist-key`,
    `persist-tun`,
    `remote-cert-tls server`,
    `cipher AES-256-GCM`,
    `data-ciphers AES-256-GCM:CHACHA20-POLY1305`,
    `auth SHA512`,
    `tls-version-min 1.3`,
    `verb 0`,
    `# Bridge helper profile only; provision and validate the transport separately`,
  ];

  if (settings.dnsLeakShield) {
    lines.push(`block-outside-dns`, `dhcp-option DNS 10.64.0.1`);
  }

  if (settings.obfuscation === 'obfs4' || settings.obfuscation === 'webtunnel' || settings.obfuscation === 'shadowsocks2022') {
    lines.push(
      `socks-proxy 127.0.0.1 1080`,
      `# Local pluggable transport: ${settings.obfuscation}`,
      `# BridgeFingerprint: ${activeBridge?.fingerprint ?? 'A8F29C4D1E70B3A91C42D6F0E81294AB77C1D0E4'}`,
    );
  }

  if (settings.doubleEncryption) {
    lines.push(`# Second-hop exit relay: ${exitServer.endpointHost} (${exitServer.countryCode})`);
  }

  return lines.join('\n');
}

export interface OsIntegrationInfo {
  id: TargetOS;
  name: string;
  tagline: string;
  clientApp: string;
  installCommand: string;
  connectCommand: string;
  steps: string[];
  supportsQr: boolean;
}

export function getOsIntegrationGuide(os: TargetOS, configFileName: string): OsIntegrationInfo {
  switch (os) {
    case 'macos':
      return {
        id: 'macos',
        name: 'macOS',
        tagline: 'Apple Silicon & Intel · macOS 13+',
        clientApp: 'Veyl Desktop / WireGuard for macOS',
        installCommand: 'brew install wireguard-tools',
        connectCommand: `sudo wg-quick up ./${configFileName}`,
        steps: [
          'Download the generated .conf file below.',
          'Import it into WireGuard for macOS or run wg-quick in Terminal.',
          'Enable "On-Demand" in Preferences for automatic kill-switch protection.',
        ],
        supportsQr: false,
      };
    case 'windows':
      return {
        id: 'windows',
        name: 'Windows',
        tagline: 'Windows 10 & 11 (x64 / ARM64)',
        clientApp: 'WireGuard / AmneziaVPN for Windows',
        installCommand: 'winget install WireGuard.WireGuard',
        connectCommand: `wireguard /installtunnelservice "${configFileName}"`,
        steps: [
          'Download the .conf profile (or .ovpn for obfs4 bridges).',
          'Click "Add Tunnel" in the Windows client and select the file.',
          'Activate the tunnel; Windows Firewall rules block non-VPN DNS leaks automatically.',
        ],
        supportsQr: false,
      };
    case 'linux':
      return {
        id: 'linux',
        name: 'Linux',
        tagline: 'Ubuntu, Fedora, Arch, Debian (Kernel 5.6+)',
        clientApp: 'wg-quick / NetworkManager',
        installCommand: 'sudo apt install -y wireguard resolvconf',
        connectCommand: `sudo install -m 600 ${configFileName} /etc/wireguard/veyl0.conf && sudo wg-quick up veyl0`,
        steps: [
          'Save the configuration with strict 0600 permissions inside /etc/wireguard/.',
          'Start the kernel-space interface using wg-quick up veyl0.',
          'Verify zero leaks with "sudo wg show" and "resolvectl status".',
        ],
        supportsQr: false,
      };
    case 'ios':
      return {
        id: 'ios',
        name: 'iOS / iPadOS',
        tagline: 'iPhone & iPad · iOS 16+',
        clientApp: 'WireGuard / AmneziaVPN (App Store)',
        installCommand: 'App Store -> WireGuard (NetworkExtension)',
        connectCommand: 'Scan QR Code directly from the WireGuard iOS app',
        steps: [
          'Open the WireGuard app and tap "+" -> "Create from QR code".',
          'Scan the ephemeral QR code rendered alongside this guide.',
          'Enable "On-Demand Activation" for Wi-Fi and Cellular.',
        ],
        supportsQr: true,
      };
    case 'android':
      return {
        id: 'android',
        name: 'Android',
        tagline: 'Android 10+ · GrapheneOS / Stock',
        clientApp: 'WireGuard / RethinkDNS / AmneziaVPN',
        installCommand: 'F-Droid / Play Store -> WireGuard',
        connectCommand: 'Scan QR Code or import .conf file',
        steps: [
          'Install WireGuard or AmneziaVPN (for DPI obfuscation) from F-Droid.',
          'Scan the QR code or import the downloaded .conf profile.',
          'Turn on "Always-on VPN" and "Block connections without VPN" in Android Settings.',
        ],
        supportsQr: true,
      };
    case 'router':
      return {
        id: 'router',
        name: 'Router / OpenWrt',
        tagline: 'OpenWrt 23+, pfSense, OPNsense, GL.iNet',
        clientApp: 'luci-proto-wireguard',
        installCommand: 'opkg update && opkg install luci-proto-wireguard kmod-wireguard',
        connectCommand: 'Import WireGuard .conf in LuCI -> Network -> Interfaces',
        steps: [
          'Protect every device on your LAN (smart TVs, IoT) with a single hardware gateway.',
          'Upload the .conf file in GL.iNet or OpenWrt LuCI interface settings.',
          'Assign the wg0 interface to the WAN firewall zone with masquerading enabled.',
        ],
        supportsQr: false,
      };
  }
}
