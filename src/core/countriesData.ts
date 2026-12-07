export type ServerRegion = 'Europe' | 'Asia-Pacific' | 'Americas' | 'Middle East & Africa';

export interface RawCountryEntry {
  code: string;
  name: string;
  city: string;
  region: ServerRegion;
  latencyMs: number;
  bandwidthGbps: number;
  supportsObfs: boolean;
  supportsDoubleHop: boolean;
  supportsP2P: boolean;
  jurisdictionNote?: string;
}

/**
 * Deliberately empty: a country is not a VPN gateway.
 * Production gateways are created by infra/hetzner and must be verified before
 * they can be advertised or selected by a client.
 */
export const ALL_COUNTRIES: RawCountryEntry[] = [];
