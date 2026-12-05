import { ALL_COUNTRIES, type RawCountryEntry, type ServerRegion } from './countriesData';

export type { ServerRegion } from './countriesData';

export type ServerCapabilityFilter = 'all' | 'fastest' | 'double-hop' | 'obfuscated' | 'p2p';
export type ServerSortOrder = 'fastest' | 'name' | 'load';

export interface VpnServer {
  id: string;
  city: string;
  country: string;
  countryCode: string;
  region: ServerRegion;
  latencyMs: number;
  loadPct: number;
  bandwidthGbps: number;
  supportsObfs: boolean;
  supportsDoubleHop: boolean;
  supportsP2P: boolean;
  ramOnly: boolean;
  jurisdictionNote: string;
  endpointHost: string;
  wgPort: number;
  obfsPort: number;
  virtualSubnet: string;
  exitIpMask: string;
  publicKey: string;
}

export interface ServerFilterOptions {
  query: string;
  region: ServerRegion | 'All';
  capability: ServerCapabilityFilter;
  sortBy?: ServerSortOrder;
}

const BASE64_CHARS = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/';

function buildDeterministicPublicKey(code: string, index: number): string {
  let seed = code.charCodeAt(0) * 131 + code.charCodeAt(1) * 37 + index * 17;
  let out = '';
  for (let i = 0; i < 43; i += 1) {
    seed = (seed * 1103515245 + 12345) & 0x7fffffff;
    out += BASE64_CHARS[seed % BASE64_CHARS.length];
  }
  return `${out}=`;
}

function hydrateCountryServer(entry: RawCountryEntry, index: number): VpnServer {
  const lower = entry.code.toLowerCase();
  const octetA = 10 + ((index * 7) % 190);
  const octetB = 12 + ((index * 13) % 230);
  const octetC = 18 + ((index * 19) % 220);
  const loadPct = 9 + ((index * 11 + entry.latencyMs) % 34);

  return {
    id: `${lower}-01`,
    city: entry.city,
    country: entry.name,
    countryCode: entry.code,
    region: entry.region,
    latencyMs: entry.latencyMs,
    loadPct,
    bandwidthGbps: entry.bandwidthGbps,
    supportsObfs: entry.supportsObfs,
    supportsDoubleHop: entry.supportsDoubleHop,
    supportsP2P: entry.supportsP2P,
    ramOnly: true,
    jurisdictionNote:
      entry.jurisdictionNote ??
      `RAM-only diskless relay · ${entry.supportsDoubleHop ? 'Multi-hop & obfs4 ready' : 'obfs4 DPI-bypass bridge'}`,
    endpointHost: `${lower}-01.veyl.net`,
    wgPort: 51820,
    obfsPort: 443,
    virtualSubnet: `10.64.${(index % 250) + 1}.${((index * 3) % 240) + 2}/32`,
    exitIpMask: `185.${octetA}.${octetB}.${octetC}`,
    publicKey: buildDeterministicPublicKey(entry.code, index),
  };
}

export const VPN_SERVERS: VpnServer[] = ALL_COUNTRIES.map(hydrateCountryServer);

export function countryCodeToFlag(code: string): string {
  const upper = code.toUpperCase();
  if (upper.length !== 2) return '';
  return String.fromCodePoint(
    0x1f1e6 + upper.charCodeAt(0) - 65,
    0x1f1e6 + upper.charCodeAt(1) - 65,
  );
}

export function filterServers(servers: VpnServer[], options: ServerFilterOptions): VpnServer[] {
  const q = options.query.trim().toLowerCase();
  const filtered = servers.filter((server) => {
    if (options.region !== 'All' && server.region !== options.region) {
      return false;
    }
    if (options.capability === 'obfuscated' && !server.supportsObfs) {
      return false;
    }
    if (options.capability === 'double-hop' && !server.supportsDoubleHop) {
      return false;
    }
    if (options.capability === 'p2p' && !server.supportsP2P) {
      return false;
    }
    if (q) {
      const hay = `${server.city} ${server.country} ${server.countryCode} ${server.region} ${server.jurisdictionNote}`.toLowerCase();
      if (!hay.includes(q)) {
        return false;
      }
    }
    return true;
  });

  const effectiveSort: ServerSortOrder =
    options.capability === 'fastest' ? 'fastest' : (options.sortBy ?? 'default' as ServerSortOrder);

  if (effectiveSort === 'fastest') {
    return [...filtered].sort((a, b) => a.latencyMs + a.loadPct * 0.25 - (b.latencyMs + b.loadPct * 0.25));
  }
  if (effectiveSort === 'name') {
    return [...filtered].sort((a, b) => a.country.localeCompare(b.country));
  }
  if (effectiveSort === 'load') {
    return [...filtered].sort((a, b) => a.loadPct - b.loadPct);
  }
  return filtered;
}

export function getFastestServer(servers: VpnServer[], requireObfs = false): VpnServer {
  const pool = requireObfs ? servers.filter((s) => s.supportsObfs) : servers;
  const source = pool.length > 0 ? pool : servers;
  return [...source].sort((a, b) => a.latencyMs + a.loadPct * 0.2 - (b.latencyMs + b.loadPct * 0.2))[0];
}

export function getOptimalDoubleHopPair(
  servers: VpnServer[],
  preferredExitId?: string,
  requireObfs = false,
): { entry: VpnServer; exit: VpnServer } {
  const eligible = servers.filter((s) => s.supportsDoubleHop && (!requireObfs || s.supportsObfs));
  const pool = eligible.length >= 2 ? eligible : servers;

  const exit =
    (preferredExitId ? servers.find((s) => s.id === preferredExitId) : undefined) ??
    pool.find((s) => s.countryCode === 'IS') ??
    pool[0];

  const entryCandidates = pool
    .filter((s) => s.countryCode !== exit.countryCode)
    .sort((a, b) => a.latencyMs - b.latencyMs);

  const entry = entryCandidates[0] ?? pool.find((s) => s.id !== exit.id) ?? exit;
  return { entry, exit };
}
