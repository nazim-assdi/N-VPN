import test from 'node:test';
import assert from 'node:assert/strict';
import {
  VPN_SERVERS,
  filterServers,
  getFastestServer,
  getOptimalDoubleHopPair,
} from './servers';
import {
  BUILTIN_BRIDGES,
  buildOpenVpnBridgeConfig,
  buildWireGuardConfig,
  deriveTunnelSummary,
  formatDuration,
  getOsIntegrationGuide,
  validateBridgeLine,
  type TunnelSettings,
} from './vpnEngine';
import { generateClientKeyMaterial } from './crypto';

const baseSettings: TunnelSettings = {
  doubleEncryption: false,
  obfuscation: 'none',
  cipherSuite: 'chacha20-x25519',
  killSwitch: true,
  dnsLeakShield: true,
  ipv6Block: true,
  postQuantumPsk: true,
  splitTunnelApps: [],
};

test('VPN_SERVERS includes comprehensive worldwide countries with unique IDs and filterServers works across regions and sorting', () => {
  assert.ok(VPN_SERVERS.length >= 180, `Expected 180+ countries, got ${VPN_SERVERS.length}`);
  const uniqueCodes = new Set(VPN_SERVERS.map((s) => s.countryCode));
  assert.equal(uniqueCodes.size, VPN_SERVERS.length);

  const obfsOnly = filterServers(VPN_SERVERS, {
    query: '',
    region: 'All',
    capability: 'obfuscated',
  });
  assert.equal(obfsOnly.length, VPN_SERVERS.length);

  const searchBangladesh = filterServers(VPN_SERVERS, {
    query: 'bangladesh',
    region: 'Asia-Pacific',
    capability: 'all',
  });
  assert.equal(searchBangladesh.length, 1);
  assert.equal(searchBangladesh[0].countryCode, 'BD');

  const sortedAlpha = filterServers(VPN_SERVERS, {
    query: '',
    region: 'All',
    capability: 'all',
    sortBy: 'name',
  });
  assert.ok(sortedAlpha[0].country.localeCompare(sortedAlpha[1].country) <= 0);
});

test('getOptimalDoubleHopPair always selects distinct countries for Entry and Exit', () => {
  const { entry, exit } = getOptimalDoubleHopPair(VPN_SERVERS, 'is-01', true);
  assert.equal(exit.id, 'is-01');
  assert.notEqual(entry.countryCode, exit.countryCode);
  assert.equal(entry.supportsObfs, true);
  assert.equal(entry.supportsDoubleHop, true);
});

test('getFastestServer returns lowest latency server respecting obfuscation filter', () => {
  const fastest = getFastestServer(VPN_SERVERS, true);
  assert.equal(fastest.supportsObfs, true);
  assert.ok(fastest.latencyMs <= 20);
});

test('validateBridgeLine accepts valid obfs4, webtunnel, and ss:// lines and rejects invalid ones', () => {
  const goodObfs = validateBridgeLine('obfs4 185.213.154.72:443 A8F29C4D cert=abc');
  assert.equal(goodObfs.valid, true);
  assert.equal(goodObfs.protocol, 'obfs4');
  assert.equal(goodObfs.endpoint, '185.213.154.72:443');

  const goodSs = validateBridgeLine('ss://Y2hhY2hhMjA=@185.203.118.41:8443#Dubai');
  assert.equal(goodSs.valid, true);
  assert.equal(goodSs.protocol, 'shadowsocks2022');

  const emptyErr = validateBridgeLine('   ');
  assert.equal(emptyErr.valid, false);
  assert.ok(emptyErr.error);

  const badProto = validateBridgeLine('wireguard-invalid 1.2.3.4');
  assert.equal(badProto.valid, false);
});

test('deriveTunnelSummary labels multi-hop and bridge as unprovisioned until deployment', () => {
  const entry = VPN_SERVERS[0];
  const exit = VPN_SERVERS[1];
  const single = deriveTunnelSummary({
    entryServer: entry,
    exitServer: exit,
    settings: baseSettings,
  });
  assert.equal(single.cipherLayers.length, 1);
  assert.equal(single.mtu, 1420);

  const doubleObfs = deriveTunnelSummary({
    entryServer: entry,
    exitServer: exit,
    settings: {
      ...baseSettings,
      doubleEncryption: true,
      obfuscation: 'webtunnel',
    },
    activeBridge: BUILTIN_BRIDGES[1],
  });
  assert.equal(doubleObfs.cipherLayers.length, 3);
  assert.match(doubleObfs.cipherLayers[1], /not active/i);
  assert.match(doubleObfs.cipherLayers[2], /requires a running bridge service/i);
  assert.equal(doubleObfs.mtu, 1280);
  assert.ok(doubleObfs.effectiveLatencyMs > single.effectiveLatencyMs);
});

test('buildWireGuardConfig and buildOpenVpnBridgeConfig emit valid client configs', async () => {
  const keys = await generateClientKeyMaterial();
  assert.ok(keys.privateKey.length >= 32);
  assert.ok(keys.preSharedKey.length >= 32);
  assert.equal(keys.algorithm, 'X25519 (Web Crypto) + 256-bit random WireGuard PSK');

  const entry = VPN_SERVERS[0];
  const exit = VPN_SERVERS[1];

  const wgAwg = buildWireGuardConfig({
    entryServer: entry,
    exitServer: exit,
    settings: { ...baseSettings, doubleEncryption: false, obfuscation: 'amneziawg' },
    keys,
    activeBridge: BUILTIN_BRIDGES[2],
  });

  assert.match(wgAwg, /\[Interface\]/);
  assert.match(wgAwg, /PrivateKey =/);
  assert.match(wgAwg, /PresharedKey =/);
  assert.match(wgAwg, /Jc = 6/);
  assert.doesNotMatch(wgAwg, /Double-Encryption Multi-Hop/);
  assert.throws(() => buildWireGuardConfig({
    entryServer: entry,
    exitServer: exit,
    settings: { ...baseSettings, doubleEncryption: true },
    keys,
  }), /Multi-hop profile export is disabled/);

  const ovpn = buildOpenVpnBridgeConfig({
    entryServer: entry,
    exitServer: exit,
    settings: { ...baseSettings, obfuscation: 'obfs4' },
    activeBridge: BUILTIN_BRIDGES[0],
  });

  assert.match(ovpn, /cipher AES-256-GCM/);
  assert.match(ovpn, /socks-proxy 127\.0\.0\.1 1080/);
  assert.match(ovpn, /block-outside-dns/);
});

test('formatDuration and getOsIntegrationGuide return deterministic formats for all OS targets', () => {
  assert.equal(formatDuration(3665), '01:01:05');
  const macGuide = getOsIntegrationGuide('macos', 'veyl.conf');
  assert.equal(macGuide.supportsQr, false);
  const iosGuide = getOsIntegrationGuide('ios', 'veyl.conf');
  assert.equal(iosGuide.supportsQr, true);
});
