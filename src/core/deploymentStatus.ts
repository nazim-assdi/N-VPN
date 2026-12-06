/**
 * Production capability switches.
 * These remain false until a real, audited service is deployed.
 */
export const DEPLOYMENT_STATUS = Object.freeze({
  vpnBackendConfigured: false,
  serverRegistryProvisioned: false,
  postQuantumKeyExchangeConfigured: false,
  systemKillSwitchEnforced: false,
  dnsLeakProtectionVerified: false,
  multiHopRoutingConfigured: false,
  serverRamOnlyVerified: false,
  ddosProtectionVerified: false,
  serverHardeningVerified: false,
  apiCertificatePinningConfigured: false,
  nativeAntiTamperConfigured: false,
});
