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

// Never manufacture an endpoint, ping, load, capacity, or capability from a country record.
function hydrateCountryServer(_entry: RawCountryEntry, _index: number): VpnServer {
  throw new Error('Country records cannot be converted into VPN gateways. Register a verified node first.');
}

export const VPN_SERVERS: VpnServer[] = ALL_COUNTRIES.length
  ? ALL_COUNTRIES.map(hydrateCountryServer)
  : [];

export function countryCodeToFlag(code: string): string {
  const upper = code.toUpperCase();
  if (!/^[A-Z]{2}$/.test(upper)) return '';
  return String.fromCodePoint(
    0x1f1e6 + upper.charCodeAt(0) - 65,
    0x1f1e6 + upper.charCodeAt(1) - 65,
  );
}

export function filterServers(servers: VpnServer[], options: ServerFilterOptions): VpnServer[] {
  const q = options.query.trim().toLowerCase();
  const filtered = servers.filter((server) => {
    if (options.region !== 'All' && server.region !== options.region) return false;
    if (options.capability === 'obfuscated' && !server.supportsObfs) return false;
    if (options.capability === 'double-hop' && !server.supportsDoubleHop) return false;
    if (options.capability === 'p2p' && !server.supportsP2P) return false;
    if (q) {
      const hay = `${server.city} ${server.country} ${server.countryCode} ${server.region}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });

  if (options.capability === 'fastest' || options.sortBy === 'fastest') {
    // Only measured latency values can be used for a speed ranking.
    return [...filtered].filter(server => server.latencyMs > 0)
      .sort((a, b) => a.latencyMs - b.latencyMs);
  }
  if (options.sortBy === 'name') return [...filtered].sort((a, b) => a.country.localeCompare(b.country));
  if (options.sortBy === 'load') {
    return [...filtered].filter(server => server.loadPct >= 0 && server.loadPct <= 100)
      .sort((a, b) => a.loadPct - b.loadPct);
  }
  return filtered;
}

export function getFastestServer(servers: VpnServer[], requireObfs = false): VpnServer | null {
  const pool = servers.filter(server => server.latencyMs > 0 && (!requireObfs || server.supportsObfs));
  return [...pool].sort((a, b) => a.latencyMs - b.latencyMs)[0] ?? null;
}

export function getOptimalDoubleHopPair(
  servers: VpnServer[],
  preferredExitId?: string,
  requireObfs = false,
): { entry: VpnServer; exit: VpnServer } | null {
  const eligible = servers.filter(server => server.supportsDoubleHop && (!requireObfs || server.supportsObfs));
  if (eligible.length < 2) return null;

  const exit = (preferredExitId ? eligible.find(server => server.id === preferredExitId) : undefined) ?? eligible[0];
  const entry = eligible.find(server => server.id !== exit.id && server.countryCode !== exit.countryCode);
  return entry ? { entry, exit } : null;
}
