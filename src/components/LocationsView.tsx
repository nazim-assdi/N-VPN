import { ArrowRight, Search } from 'lucide-react';
import { useMemo, useState } from 'react';
import { DEPLOYMENT_STATUS } from '../core/deploymentStatus';
import {
  VPN_SERVERS,
  countryCodeToFlag,
  filterServers,
  type ServerCapabilityFilter,
  type ServerRegion,
  type ServerSortOrder,
  type VpnServer,
} from '../core/servers';

interface LocationsViewProps {
  entryServer: VpnServer;
  exitServer: VpnServer;
  doubleEncryption: boolean;
  onSelectExitServer: (server: VpnServer) => void;
  onSelectEntryServer: (server: VpnServer) => void;
  onToggleDoubleEncryption: (enabled: boolean) => void;
}

const CAPABILITY_TABS: { id: ServerCapabilityFilter; label: string }[] = [
  { id: 'all', label: 'All Countries' },
  { id: 'fastest', label: 'Fastest' },
  { id: 'obfuscated', label: 'Obfuscated' },
  { id: 'double-hop', label: 'Double-Hop' },
  { id: 'p2p', label: 'P2P' },
];

const REGIONS: (ServerRegion | 'All')[] = [
  'All',
  'Europe',
  'Asia-Pacific',
  'Americas',
  'Middle East & Africa',
];

export function LocationsView({
  entryServer,
  exitServer,
  doubleEncryption,
  onSelectExitServer,
  onSelectEntryServer,
  onToggleDoubleEncryption,
}: LocationsViewProps) {
  const [query, setQuery] = useState('');
  const [region, setRegion] = useState<ServerRegion | 'All'>('All');
  const [capability, setCapability] = useState<ServerCapabilityFilter>('all');
  const [sortBy, setSortBy] = useState<ServerSortOrder>('fastest');

  const filteredServers = useMemo(
    () => filterServers(VPN_SERVERS, { query, region, capability, sortBy }),
    [query, region, capability, sortBy],
  );

  return (
    <div className="space-y-6">
      {!DEPLOYMENT_STATUS.serverRegistryProvisioned && (
        <div className="rounded-lg border border-amber-300 bg-amber-50 px-4 py-3 text-sm text-amber-950 dark:border-amber-900/70 dark:bg-amber-950/20 dark:text-amber-100">
          No verified N-VPN gateway is registered yet. Provision a gateway and verify its firewall, DNS, IPv4/IPv6 egress and client handshake before it is shown as available.
        </div>
      )}
      <section className="rounded-xl border border-slate-200 bg-white p-6 dark:border-slate-800 dark:bg-slate-900">
        <div className="flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
          <div>
            <h1 className="text-xl font-semibold text-slate-900 dark:text-slate-100">
              Verified N-VPN gateways ({VPN_SERVERS.length})
            </h1>
            <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
              {doubleEncryption
                ? `Two-hop preview: ${entryServer.country} (${entryServer.countryCode}) -> ${exitServer.country} (${exitServer.countryCode})`
                : `Selected destination preview: ${exitServer.country} · ${exitServer.city}`}
            </p>
          </div>

          <div className="flex items-center gap-2 rounded-lg bg-slate-100 p-1 self-start dark:bg-slate-800">
            <button
              type="button"
              onClick={() => onToggleDoubleEncryption(false)}
              className={`rounded-md px-3 py-1.5 text-xs font-medium transition-colors whitespace-nowrap shrink-0 ${
                !doubleEncryption
                  ? 'bg-white text-slate-900 shadow-xs dark:bg-slate-900 dark:text-slate-100'
                  : 'text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-slate-100'
              }`}
            >
              Single-Hop
            </button>
            <button
              type="button"
              onClick={() => onToggleDoubleEncryption(true)}
              className={`rounded-md px-3 py-1.5 text-xs font-medium transition-colors whitespace-nowrap shrink-0 ${
                doubleEncryption
                  ? 'bg-white text-slate-900 shadow-xs dark:bg-slate-900 dark:text-slate-100'
                  : 'text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-slate-100'
              }`}
            >
              Two-Hop Preview
            </button>
          </div>
        </div>

        {/* Search, Region & Sort Controls */}
        <div className="mt-5 flex flex-col gap-3">
          <div className="flex flex-col gap-3 sm:flex-row">
            <div className="relative flex-1">
              <label htmlFor="server-search" className="sr-only">
                Search any country, city, or capability
              </label>
              <Search className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-slate-400" />
              <input
                id="server-search"
                type="search"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Search any country, city, or ISO code..."
                className="min-h-[40px] w-full rounded-lg border border-slate-200 bg-white pr-3 pl-9 text-sm text-slate-900 placeholder:text-slate-400 focus:border-blue-600 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
              />
            </div>

            <div className="flex gap-3">
              <div>
                <label htmlFor="region-select" className="sr-only">
                  Filter by region
                </label>
                <select
                  id="region-select"
                  value={region}
                  onChange={(e) => setRegion(e.target.value as ServerRegion | 'All')}
                  className="min-h-[40px] w-full rounded-lg border border-slate-200 bg-white px-3 text-sm text-slate-700 focus:border-blue-600 focus:outline-none sm:w-44 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-200"
                >
                  {REGIONS.map((r) => (
                    <option key={r} value={r}>
                      {r === 'All' ? 'All Regions' : r}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label htmlFor="sort-select" className="sr-only">
                  Sort countries
                </label>
                <select
                  id="sort-select"
                  value={sortBy}
                  onChange={(e) => setSortBy(e.target.value as ServerSortOrder)}
                  className="min-h-[40px] w-full rounded-lg border border-slate-200 bg-white px-3 text-sm text-slate-700 focus:border-blue-600 focus:outline-none sm:w-40 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-200"
                >
                  <option value="fastest">Fastest Ping</option>
                  <option value="name">Country A–Z</option>
                  <option value="load">Lowest Load</option>
                </select>
              </div>
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3">
            <div
              role="tablist"
              aria-label="Server capabilities"
              className="flex flex-wrap items-center gap-1 rounded-lg bg-slate-100 p-1 dark:bg-slate-800"
            >
              {CAPABILITY_TABS.map((tab) => (
                <button
                  key={tab.id}
                  type="button"
                  role="tab"
                  aria-selected={capability === tab.id}
                  onClick={() => setCapability(tab.id)}
                  className={`rounded-md px-3 py-1.5 text-xs font-medium transition-colors whitespace-nowrap shrink-0 ${
                    capability === tab.id
                      ? 'bg-white text-slate-900 shadow-xs dark:bg-slate-900 dark:text-slate-100'
                      : 'text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-slate-100'
                  }`}
                >
                  {tab.label}
                </button>
              ))}
            </div>

            <span className="font-mono text-xs text-slate-500 tabular-nums dark:text-slate-400">
              Showing {filteredServers.length} of {VPN_SERVERS.length} registered gateways
            </span>
          </div>
        </div>
      </section>

      {/* Server List */}
      <section
        aria-label="Available VPN Servers"
        className="overflow-hidden rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900"
      >
        {filteredServers.length === 0 ? (
          <div className="px-6 py-12 text-center">
            <p className="text-sm font-medium text-slate-900 dark:text-slate-100">
              No countries match your current filter.
            </p>
            <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
              Try clearing the search term or switching back to All Regions.
            </p>
            <button
              type="button"
              onClick={() => {
                setQuery('');
                setRegion('All');
                setCapability('all');
              }}
              className="mt-4 inline-flex min-h-[40px] items-center rounded-lg border border-slate-200 bg-white px-4 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
            >
              Clear Filters
            </button>
          </div>
        ) : (
          <div className="divide-y divide-slate-100 dark:divide-slate-800">
            {filteredServers.map((server) => {
              const isExit = exitServer.id === server.id;
              const isEntry = doubleEncryption && entryServer.id === server.id;

              return (
                <div
                  key={server.id}
                  className="flex flex-col gap-3 px-6 py-4 transition-colors hover:bg-slate-50/70 sm:flex-row sm:items-center sm:justify-between dark:hover:bg-slate-800/40"
                >
                  <div className="flex min-w-0 items-start gap-3.5">
                    <span aria-hidden="true" className="mt-0.5 text-xl leading-none">
                      {countryCodeToFlag(server.countryCode)}
                    </span>
                    <div className="min-w-0">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="text-sm font-semibold text-slate-900 dark:text-slate-100">
                          {server.country}
                        </span>
                        <span className="text-xs text-slate-500 dark:text-slate-400">
                          {server.city} · {server.countryCode}
                        </span>
                        {isExit && (
                          <span className="text-xs font-medium text-emerald-700 dark:text-emerald-400">
                            · Selected Preview
                          </span>
                        )}
                        {isEntry && (
                          <span className="text-xs font-medium text-blue-700 dark:text-blue-400">
                            · Selected Entry Preview
                          </span>
                        )}
                      </div>

                      <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
                        {server.jurisdictionNote}
                        {' · '}
                        {server.supportsObfs ? 'Obfuscation provisioned' : 'No verified relay capability'}
                        {server.supportsDoubleHop ? ' · Multi-Hop' : ''}
                        {server.supportsP2P ? ' · P2P' : ''}
                      </p>
                    </div>
                  </div>

                  <div className="flex flex-wrap items-center gap-4 shrink-0 pl-8 sm:pl-0">
                    <div className="flex items-center gap-4 font-mono text-xs text-slate-600 tabular-nums dark:text-slate-400">
                      <span>{server.latencyMs > 0 ? `Measured ping: ${server.latencyMs} ms` : 'Ping: not measured'}</span>
                      <span>Load: not measured</span>
                      <span>Capacity: not published</span>
                    </div>

                    {doubleEncryption ? (
                      <div className="flex items-center gap-2">
                        <button
                          type="button"
                          onClick={() => onSelectEntryServer(server)}
                          disabled={!server.supportsDoubleHop || server.id === exitServer.id}
                          className={`min-h-[36px] rounded-lg border px-3 py-1.5 text-xs font-medium transition-colors whitespace-nowrap disabled:opacity-40 ${
                            isEntry
                              ? 'border-blue-600 bg-blue-600 text-white'
                              : 'border-slate-200 bg-white text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200'
                          }`}
                        >
                          {isEntry ? 'Entry Selected' : 'Set Entry'}
                        </button>
                        <button
                          type="button"
                          onClick={() => onSelectExitServer(server)}
                          disabled={server.id === entryServer.id}
                          className={`min-h-[36px] rounded-lg border px-3 py-1.5 text-xs font-medium transition-colors whitespace-nowrap disabled:opacity-40 ${
                            isExit
                              ? 'border-emerald-600 bg-emerald-600 text-white'
                              : 'border-slate-200 bg-white text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200'
                          }`}
                        >
                          {isExit ? 'Exit Selected' : 'Set Exit'}
                        </button>
                      </div>
                    ) : (
                      <button
                        type="button"
                        onClick={() => onSelectExitServer(server)}
                        className={`inline-flex min-h-[36px] items-center gap-1.5 rounded-lg px-3.5 py-1.5 text-xs font-medium transition-colors whitespace-nowrap ${
                          isExit
                            ? 'bg-emerald-600 text-white dark:bg-emerald-500 dark:text-slate-950'
                            : 'border border-slate-200 bg-white text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:bg-slate-700'
                        }`}
                      >
                        {isExit ? 'Selected' : 'Select'}
                        {!isExit && <ArrowRight className="h-3.5 w-3.5" />}
                      </button>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </section>
    </div>
  );
}
