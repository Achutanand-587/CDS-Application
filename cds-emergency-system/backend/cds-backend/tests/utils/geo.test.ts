import { haversineDistance } from '../../src/utils/geo';

describe('Geo Utils', () => {
  describe('haversineDistance', () => {
    it('should return 0 for same point', () => {
      const distance = haversineDistance(17.385, 78.4867, 17.385, 78.4867);
      expect(distance).toBeCloseTo(0, 0);
    });

    it('should calculate distance between two known points in Hyderabad', () => {
      // Apollo Hospital (17.4326, 78.4072) to NIMS Hospital (17.3950, 78.4744)
      const distance = haversineDistance(17.4326, 78.4072, 17.3950, 78.4744);
      // Expected: ~8.1 km
      expect(distance).toBeGreaterThan(7000);
      expect(distance).toBeLessThan(10000);
    });

    it('should be symmetric', () => {
      const d1 = haversineDistance(17.385, 78.4867, 17.4326, 78.4072);
      const d2 = haversineDistance(17.4326, 78.4072, 17.385, 78.4867);
      expect(d1).toBeCloseTo(d2, 2);
    });

    it('should handle antipodal points', () => {
      // Should be approximately half earth circumference (~20000 km)
      const distance = haversineDistance(0, 0, 0, 180);
      expect(distance).toBeGreaterThan(19000000);
      expect(distance).toBeLessThan(21000000);
    });
  });
});
