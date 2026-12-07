import test from 'node:test';
import assert from 'node:assert/strict';
import {
  VPN_SERVERS,
  filterServers,
  getFastestServer,
  getOptimalDoubleHopPair,
  type VpnServer,
} from './servers';
import {
  BUILTIN_BRIDGES,
  buildOpenVpnBridgeConfig,
  buildWireGuardConfig,
  deriveTunnelSummary,
  formatDuration,
  getOsIntegrationGuide,
  validateBridgeLine,
  type BridgeRelay,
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
  postQuantumPsk: false,
  splitTunnelApps: [],
};

const gateway = (id: string, countryCode: string, latencyMs = 0): VpnServer => ({
  id,
  city: id,
  country: countryCode,
  countryCode,
  region: countryCode === 'SG' ? 'Asia-Pacific' : 'Europe',
  latencyMs,
  loadPct: 0,
  bandwidthGbps: 0,
  supportsObfs: false,
  supportsDoubleHop: false,
  supportsP2P: false,
  ramOnly: false,
  jurisdictionNote: 'Test fixture only',
  endpointHost: '127.0.0.1',
  wgPort: 51820,
  obfsPort: 443,
  virtualSubnet: '10.64.0.2/32',
  exitIpMask: 'Not measured',
  publicKey: '',
});

test('the public VPN server directory is empty until real gateways are registered', () => {
  assert.deepEqual(VPN_SERVERS, []);
  assert.deepEqual(filterServers(VPN_SERVERS, {
    query: '', region: 'All', capability: 'all', sortBy: 'fastest',
  }), []);
  assert.equal(getFastestServer(VPN_SERVERS), null);
  assert.equal(getOptimalDoubleHopPair(VPN_SERVERS), null);
});

test('server selection uses only real, measured and explicitly capable gateways', () => {
  const unmeasured = gateway('sin-01', 'SG');
  const measured = { ...gateway('fsn-01', 'DE', 22), supportsDoubleHop: true };
  const measured2 = { ...gateway('hel-01', 'FI', 35), supportsDoubleHop: true };
  assert.equal(getFastestServer([unmeasured, measured])?.id, 'fsn-01');
  assert.equal(getOptimalDoubleHopPair([measured, measured2])?.entry.id, 'hel-01');
  assert.equal(getOptimalDoubleHopPair([measured])?.exit.id, undefined);
  assert.equal(filterServers([unmeasured, measured], {
    query: '', region: 'All', capability: 'fastest',
  }).length, 1);
});

test('no unprovisioned built-in bridges are advertised', () => {
  assert.deepEqual(BUILTIN_BRIDGES, []);
});

test('bridge parser validates syntax without claiming a relay is live', () => {
  const goodObfs = validateBridgeLine('obfs4 relay.example.org:443 A8F29C4D cert=abc');
  assert.equal(goodObfs.valid, true);
  assert.equal(goodObfs.protocol, 'obfs4');
  assert.equal(goodObfs.endpoint, 'relay.example.org:443');

  const goodSs = validateBridgeLine('ss://Y2hhY2hhMjA=@relay.example.org:8443#Dubai');
  assert.equal(goodSs.valid, true);
  assert.equal(goodSs.protocol, 'shadowsocks2022');

  assert.equal(validateBridgeLine('   ').valid, false);
  assert.equal(validateBridgeLine('wireguard-invalid 1.2.3.4').valid, false);
});

test('unprovisioned gateways never receive invented latency or exit-IP telemetry', () => {
  const entry = gateway('entry-fixture', 'DE');
  const exit = gateway('exit-fixture', 'SG');
  const summary = deriveTunnelSummary({ entryServer: entry, exitServer: exit, settings: baseSettings });
  assert.equal(summary.effectiveLatencyMs, 0);
  assert.match(summary.exitIp, /Unavailable/i);
  assert.match(summary.dnsIp, /not yet verified/i);
});

test('profile builders fail closed until an authenticated production registry is deployed', async () => {
  const keys = await generateClientKeyMaterial();
  assert.equal(Buffer.from(keys.privateKey, 'base64').length, 32);
  assert.equal(Buffer.from(keys.publicKey, 'base64').length, 32);
  assert.equal(Buffer.from(keys.preSharedKey, 'base64').length, 32);

  const entry = gateway('entry-fixture', 'DE');
  const exit = gateway('exit-fixture', 'SG');
  assert.throws(
    () => buildWireGuardConfig({ entryServer: entry, exitServer: exit, settings: baseSettings, keys }),
    /Profile export is disabled until a production VPN backend/,
  );

  const bridge: BridgeRelay = {
    id: 'bridge-fixture', label: 'Fixture bridge', protocol: 'obfs4',
    region: 'Europe', endpoint: '127.0.0.1:443', fingerprint: 'UNPROVISIONED',
    transportParams: '',
  };
  assert.throws(
    () => buildOpenVpnBridgeConfig({
      entryServer: entry, exitServer: exit,
      settings: { ...baseSettings, obfuscation: 'obfs4' }, activeBridge: bridge,
    }),
    /OpenVPN profile export is disabled until production server endpoints/,
  );
});

test('duration and OS integration guides return N-VPN-branded deterministic values', () => {
  assert.equal(formatDuration(3665), '01:01:05');
  assert.equal(getOsIntegrationGuide('macos', 'nvpn.conf').supportsQr, false);
  assert.equal(getOsIntegrationGuide('ios', 'nvpn.conf').supportsQr, true);
  assert.match(getOsIntegrationGuide('linux', 'nvpn.conf').connectCommand, /nvpn0/);
});
