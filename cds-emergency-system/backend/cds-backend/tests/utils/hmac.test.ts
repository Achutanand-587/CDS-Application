import { computeHmac, verifyHmac } from '../../src/utils/hmac';

describe('HMAC Utils', () => {
  const secret = 'test_secret_key_12345678';
  const payload = JSON.stringify({ device_id: 'EDGE-001', incident_hash: 'abc123' });

  describe('computeHmac', () => {
    it('should produce a consistent hex signature', () => {
      const sig1 = computeHmac(payload, secret);
      const sig2 = computeHmac(payload, secret);
      expect(sig1).toBe(sig2);
      expect(sig1).toMatch(/^[a-f0-9]{64}$/); // SHA-256 produces 64 hex chars
    });

    it('should produce different signatures for different payloads', () => {
      const sig1 = computeHmac(payload, secret);
      const sig2 = computeHmac('different payload', secret);
      expect(sig1).not.toBe(sig2);
    });

    it('should produce different signatures for different secrets', () => {
      const sig1 = computeHmac(payload, secret);
      const sig2 = computeHmac(payload, 'other_secret_key_87654321');
      expect(sig1).not.toBe(sig2);
    });
  });

  describe('verifyHmac', () => {
    it('should return true for valid signature', () => {
      const sig = computeHmac(payload, secret);
      expect(verifyHmac(payload, sig, secret)).toBe(true);
    });

    it('should return false for tampered payload', () => {
      const sig = computeHmac(payload, secret);
      expect(verifyHmac('tampered', sig, secret)).toBe(false);
    });

    it('should return false for wrong secret', () => {
      const sig = computeHmac(payload, secret);
      expect(verifyHmac(payload, sig, 'wrong_secret_key_00000000')).toBe(false);
    });

    it('should return false for malformed signature', () => {
      expect(verifyHmac(payload, 'not_a_valid_hex_string_64chars_long_aabbccdd0011223344556677', secret)).toBe(false);
    });
  });
});
