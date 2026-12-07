import { ArrowRight, Check, Search, X } from 'lucide-react';
import { useEffect, useMemo, useRef, useState } from 'react';
import {
  VPN_SERVERS,
  countryCodeToFlag,
  filterServers,
  type ServerRegion,
  type ServerSortOrder,
  type VpnServer,
} from '../core/servers';

interface CountryPickerModalProps {
  open: boolean;
  mode: 'entry' | 'exit';
  doubleEncryption: boolean;
  entryServer: VpnServer;
  exitServer: VpnServer;
  onClose: () => void;
  onSelect: (server: VpnServer) => void;
}

const REGIONS: (ServerRegion | 'All')[] = [
  'All',
  'Europe',
  'Asia-Pacific',
  'Americas',
  'Middle East & Africa',
];

export function CountryPickerModal({
  open,
  mode,
  doubleEncryption,
  entryServer,
  exitServer,
  onClose,
  onSelect,
}: CountryPickerModalProps) {
  const [query, setQuery] = useState('');
  const [region, setRegion] = useState<ServerRegion | 'All'>('All');
  const [sortBy, setSortBy] = useState<ServerSortOrder>('fastest');
  const searchRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (!open) return;
    setQuery('');
    const timer = window.setTimeout(() => searchRef.current?.focus(), 20);
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKeyDown);
    return () => {
      window.clearTimeout(timer);
      window.removeEventListener('keydown', onKeyDown);
    };
  }, [open, onClose]);

  const results = useMemo(
    () =>
      filterServers(VPN_SERVERS, {
        query,
        region,
        capability: mode === 'entry' && doubleEncryption ? 'double-hop' : 'all',
        sortBy,
      }),
    [query, region, mode, doubleEncryption, sortBy],
  );

  if (!open) return null;

  const activeId = mode === 'entry' ? entryServer.id : exitServer.id;
  const blockedId = doubleEncryption ? (mode === 'entry' ? exitServer.id : entryServer.id) : null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-start justify-center bg-slate-950/50 px-4 pt-12 pb-6 backdrop-blur-xs sm:pt-16"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="country-picker-title"
        className="flex max-h-[82vh] w-full max-w-2xl flex-col overflow-hidden rounded-xl border border-slate-200 bg-white shadow-xl dark:border-slate-800 dark:bg-slate-900"
      >
        {/* Header */}
        <div className="flex items-center justify-between gap-4 border-b border-slate-100 px-5 py-4 dark:border-slate-800">
          <div>
            <h2
              id="country-picker-title"
              className="text-base font-semibold text-slate-900 dark:text-slate-100"
            >
              {mode === 'entry'
                ? 'Select Entry Country (Outer Hop)'
                : doubleEncryption
                  ? 'Select Exit Country (Inner Hop)'
                  : 'Select VPN Country'}
            </h2>
            <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
              {VPN_SERVERS.length} sample countries · No production relays are provisioned or verified
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close country selector"
            className="inline-flex h-9 w-9 items-center justify-center rounded-lg border border-slate-200 text-slate-500 hover:bg-slate-50 hover:text-slate-900 dark:border-slate-700 dark:text-slate-400 dark:hover:bg-slate-800 dark:hover:text-slate-100"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* Search + Region + Sort */}
        <div className="space-y-3 border-b border-slate-100 px-5 py-3.5 dark:border-slate-800">
          <div className="flex flex-col gap-2.5 sm:flex-row">
            <div className="relative flex-1">
              <label htmlFor="modal-country-search" className="sr-only">
                Search any country or city
              </label>
              <Search className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-slate-400" />
              <input
                ref={searchRef}
                id="modal-country-search"
                type="search"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Search any country, city, or ISO code (e.g. Bangladesh, CH, Tokyo)..."
                className="min-h-[40px] w-full rounded-lg border border-slate-200 bg-white pr-3 pl-9 text-sm text-slate-900 placeholder:text-slate-400 focus:border-blue-600 focus:outline-none dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
              />
            </div>

            <div>
              <label htmlFor="modal-sort-select" className="sr-only">
                Sort countries
              </label>
              <select
                id="modal-sort-select"
                value={sortBy}
                onChange={(e) => setSortBy(e.target.value as ServerSortOrder)}
                className="min-h-[40px] w-full rounded-lg border border-slate-200 bg-white px-3 text-xs font-medium text-slate-700 focus:border-blue-600 focus:outline-none sm:w-36 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-200"
              >
                <option value="fastest">Fastest Ping</option>
                <option value="name">Country A–Z</option>
                <option value="load">Lowest Load</option>
              </select>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-1 rounded-lg bg-slate-100 p-1 dark:bg-slate-800">
            {REGIONS.map((r) => (
              <button
                key={r}
                type="button"
                onClick={() => setRegion(r)}
                className={`rounded-md px-2.5 py-1 text-xs font-medium transition-colors whitespace-nowrap shrink-0 ${
                  region === r
                    ? 'bg-white text-slate-900 shadow-xs dark:bg-slate-900 dark:text-slate-100'
                    : 'text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-slate-100'
                }`}
              >
                {r === 'All' ? 'All Regions' : r}
              </button>
            ))}
          </div>
        </div>

        {/* Scrollable Country List */}
        <div className="flex-1 divide-y divide-slate-100 overflow-y-auto px-5 dark:divide-slate-800">
          {results.length === 0 ? (
            <div className="py-10 text-center">
              <p className="text-sm font-medium text-slate-900 dark:text-slate-100">
                No matching countries found.
              </p>
              <button
                type="button"
                onClick={() => {
                  setQuery('');
                  setRegion('All');
                }}
                className="mt-3 rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:text-slate-300"
              >
                Reset Search
              </button>
            </div>
          ) : (
            results.map((server) => {
              const isSelected = server.id === activeId;
              const isBlocked = server.id === blockedId;
              return (
                <button
                  key={server.id}
                  type="button"
                  disabled={isBlocked}
                  onClick={() => {
                    onSelect(server);
                    onClose();
                  }}
                  className="flex w-full items-center justify-between gap-4 py-3 text-left transition-colors hover:bg-slate-50/80 disabled:cursor-not-allowed disabled:opacity-45 dark:hover:bg-slate-800/40"
                >
                  <div className="flex min-w-0 items-center gap-3">
                    <span aria-hidden="true" className="text-lg leading-none">
                      {countryCodeToFlag(server.countryCode)}
                    </span>
                    <div className="min-w-0">
                      <p className="truncate text-sm font-medium text-slate-900 dark:text-slate-100">
                        {server.country}
                        <span className="ml-2 text-xs font-normal text-slate-500 dark:text-slate-400">
                          {server.city} · {server.countryCode}
                        </span>
                      </p>
                      <p className="truncate text-xs text-slate-500 dark:text-slate-400">
                        {server.region} · sample entry
                        {isBlocked ? ' · Already assigned to paired hop' : ''}
                      </p>
                    </div>
                  </div>

                  <div className="flex items-center gap-3 shrink-0">
                    <span className="font-mono text-xs text-slate-600 tabular-nums dark:text-slate-400">
                      {server.latencyMs > 0 ? `${server.latencyMs} ms` : 'N/A'}
                    </span>
                    {isSelected ? (
                      <Check className="h-4 w-4 text-emerald-600 dark:text-emerald-400" />
                    ) : (
                      <ArrowRight className="h-3.5 w-3.5 text-slate-400" />
                    )}
                  </div>
                </button>
              );
            })
          )}
        </div>
      </div>
    </div>
  );
}
