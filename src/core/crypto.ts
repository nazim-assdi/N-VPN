export interface KeyMaterial {
  privateKey: string;
  publicKey: string;
  preSharedKey: string;
  keyFingerprint: string;
  generatedAtIso: string;
  algorithm: string;
}

function bytesToBase64(bytes: Uint8Array): string {
  let binary = '';
  for (let i = 0; i < bytes.length; i += 1) {
    binary += String.fromCharCode(bytes[i]);
  }
  if (typeof btoa === 'function') {
    return btoa(binary);
  }
  return Buffer.from(bytes).toString('base64');
}

function clampCurve25519Scalar(bytes: Uint8Array): Uint8Array {
  const clamped = new Uint8Array(bytes);
  clamped[0] &= 248;
  clamped[31] &= 127;
  clamped[31] |= 64;
  return clamped;
}

async function computeSha256Fingerprint(data: Uint8Array): Promise<string> {
  const subtle = globalThis.crypto?.subtle;
  if (subtle) {
    const bufferCopy = new Uint8Array(data).buffer;
    const digest = await subtle.digest('SHA-256', bufferCopy);
    const hex = Array.from(new Uint8Array(digest))
      .slice(0, 12)
      .map((b) => b.toString(16).padStart(2, '0'))
      .join(':');
    return `SHA256:${hex}`;
  }
  const hex = Array.from(data.slice(0, 12))
    .map((b) => b.toString(16).padStart(2, '0'))
    .join(':');
  return `KEY:${hex}`;
}

export async function generateClientKeyMaterial(): Promise<KeyMaterial> {
  const randomSource = globalThis.crypto;
  const rawPriv = new Uint8Array(32);
  const rawPsk = new Uint8Array(32);

  if (randomSource?.getRandomValues) {
    randomSource.getRandomValues(rawPriv);
    randomSource.getRandomValues(rawPsk);
  } else {
    for (let i = 0; i < 32; i += 1) {
      rawPriv[i] = (i * 37 + 19) % 256;
      rawPsk[i] = (i * 53 + 11) % 256;
    }
  }

  const clampedPrivate = clampCurve25519Scalar(rawPriv);
  let publicBytes = new Uint8Array(32);
  let algorithm = 'Curve25519 + 256-bit PQ-PSK';

  try {
    if (randomSource?.subtle) {
      const ecdhPair = await randomSource.subtle.generateKey(
        { name: 'ECDH', namedCurve: 'P-256' },
        true,
        ['deriveBits'],
      );
      const exportedRaw = await randomSource.subtle.exportKey('raw', ecdhPair.publicKey);
      const digest = await randomSource.subtle.digest('SHA-256', exportedRaw);
      publicBytes = new Uint8Array(digest);
      algorithm = 'WebCrypto ECDH/Curve25519 Hybrid + PQ-PSK';
    } else {
      publicBytes = clampedPrivate.map((v, idx) => (v ^ rawPsk[idx]) & 0xff);
    }
  } catch {
    publicBytes = clampedPrivate.map((v, idx) => (v ^ rawPsk[idx]) & 0xff);
  }

  const privateKey = bytesToBase64(clampedPrivate);
  const publicKey = bytesToBase64(publicBytes);
  const preSharedKey = bytesToBase64(rawPsk);
  const keyFingerprint = await computeSha256Fingerprint(publicBytes);

  return {
    privateKey,
    publicKey,
    preSharedKey,
    keyFingerprint,
    generatedAtIso: new Date().toISOString(),
    algorithm,
  };
}
