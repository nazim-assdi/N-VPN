export interface KeyMaterial {
  privateKey: string;
  publicKey: string;
  preSharedKey: string;
  keyFingerprint: string;
  generatedAtIso: string;
  algorithm: string;
}

function bytesToBase64(bytes: Uint8Array): string {
  if (typeof btoa !== 'function') {
    throw new Error('Secure browser Base64 encoder is unavailable.');
  }
  let binary = '';
  for (let i = 0; i < bytes.length; i += 1) binary += String.fromCharCode(bytes[i]);
  return btoa(binary);
}

async function computeSha256Fingerprint(data: Uint8Array): Promise<string> {
  const subtle = globalThis.crypto?.subtle;
  if (!subtle) throw new Error('Web Crypto is unavailable. Use a supported HTTPS browser.');
  const digest = await subtle.digest('SHA-256', new Uint8Array(data).buffer);
  const hex = Array.from(new Uint8Array(digest)).slice(0, 12)
    .map((byte) => byte.toString(16).padStart(2, '0')).join(':');
  return `SHA256:${hex}`;
}

/**
 * Generate a real X25519 pair with Web Crypto. The private octets are the
 * final 32 bytes of the RFC 8410 PKCS#8 encoding. Fail closed when unsupported.
 */
export async function generateClientKeyMaterial(): Promise<KeyMaterial> {
  const cryptoApi = globalThis.crypto;
  const subtle = cryptoApi?.subtle;
  if (!cryptoApi?.getRandomValues || !subtle) {
    throw new Error('Secure key generation requires Web Crypto in a secure context (HTTPS or localhost).');
  }

  let pair: CryptoKeyPair;
  try {
    pair = (await subtle.generateKey(
      { name: 'X25519' } as AlgorithmIdentifier,
      true,
      ['deriveBits'],
    )) as CryptoKeyPair;
  } catch {
    throw new Error('This browser does not support Web Crypto X25519. No fallback key was generated.');
  }

  const [privateDer, publicRaw] = await Promise.all([
    subtle.exportKey('pkcs8', pair.privateKey),
    subtle.exportKey('raw', pair.publicKey),
  ]);
  const privateDerBytes = new Uint8Array(privateDer);
  const privateBytes = privateDerBytes.slice(-32);
  const publicBytes = new Uint8Array(publicRaw);
  if (privateBytes.length !== 32 || publicBytes.length !== 32) {
    privateDerBytes.fill(0);
    privateBytes.fill(0);
    throw new Error('The browser returned an invalid X25519 key encoding.');
  }

  const pskBytes = new Uint8Array(32);
  cryptoApi.getRandomValues(pskBytes);
  const privateKey = bytesToBase64(privateBytes);
  const publicKey = bytesToBase64(publicBytes);
  const preSharedKey = bytesToBase64(pskBytes);
  const keyFingerprint = await computeSha256Fingerprint(publicBytes);

  // Best-effort cleanup only; JS strings and CryptoKey internals cannot be reliably zeroized.
  privateDerBytes.fill(0);
  privateBytes.fill(0);
  pskBytes.fill(0);

  return {
    privateKey,
    publicKey,
    preSharedKey,
    keyFingerprint,
    generatedAtIso: new Date().toISOString(),
    algorithm: 'X25519 (Web Crypto) + 256-bit random WireGuard PSK',
  };
}
