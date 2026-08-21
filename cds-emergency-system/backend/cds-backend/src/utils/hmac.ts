import crypto from 'crypto';

/**
 * Compute HMAC-SHA256 signature of a payload.
 */
export function computeHmac(payload: string, secret: string): string {
  return crypto.createHmac('sha256', secret).update(payload, 'utf8').digest('hex');
}

/**
 * Verify HMAC-SHA256 signature using timing-safe comparison.
 */
export function verifyHmac(payload: string, signature: string, secret: string): boolean {
  const expected = computeHmac(payload, secret);
  if (expected.length !== signature.length) return false;
  return crypto.timingSafeEqual(Buffer.from(expected, 'hex'), Buffer.from(signature, 'hex'));
}
