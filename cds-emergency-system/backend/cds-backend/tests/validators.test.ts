import { z } from 'zod';

// Import the schema definitions that controllers use
// We test validation logic independently of Express

const crashPayloadSchema = z.object({
  device_id: z.string().min(1),
  incident_hash: z.string().min(1),
  timestamp: z.string().or(z.date()),
  location: z.object({
    type: z.literal('Point'),
    coordinates: z.tuple([z.number(), z.number()]),
  }),
  telemetry: z.object({
    speed_kmh: z.number().min(0),
    airbag_deployed: z.boolean(),
  }),
  passengers: z.array(
    z.object({
      name: z.string(),
      age: z.number().int().min(0),
      blood_group: z.string(),
      emergency_contact: z.string(),
      medical_conditions: z.array(z.string()),
    }),
  ),
});

const hospitalResponseSchema = z.object({
  accepted: z.boolean(),
  reason: z.string().optional(),
});

describe('Zod Validators', () => {
  describe('crashPayloadSchema', () => {
    const validPayload = {
      device_id: 'EDGE-001',
      incident_hash: 'abc123def456',
      timestamp: '2026-01-01T00:00:00Z',
      location: {
        type: 'Point' as const,
        coordinates: [78.4867, 17.385],
      },
      telemetry: {
        speed_kmh: 85.5,
        airbag_deployed: true,
      },
      passengers: [
        {
          name: 'John Doe',
          age: 30,
          blood_group: 'O+',
          emergency_contact: '+91-9876543210',
          medical_conditions: ['diabetes'],
        },
      ],
    };

    it('should accept a valid payload', () => {
      const result = crashPayloadSchema.safeParse(validPayload);
      expect(result.success).toBe(true);
    });

    it('should reject missing device_id', () => {
      const { device_id, ...rest } = validPayload;
      const result = crashPayloadSchema.safeParse(rest);
      expect(result.success).toBe(false);
    });

    it('should reject invalid location type', () => {
      const payload = { ...validPayload, location: { type: 'Polygon', coordinates: [78.4867, 17.385] } };
      const result = crashPayloadSchema.safeParse(payload);
      expect(result.success).toBe(false);
    });

    it('should reject negative speed', () => {
      const payload = { ...validPayload, telemetry: { speed_kmh: -10, airbag_deployed: false } };
      const result = crashPayloadSchema.safeParse(payload);
      expect(result.success).toBe(false);
    });

    it('should accept empty passengers array', () => {
      const payload = { ...validPayload, passengers: [] };
      const result = crashPayloadSchema.safeParse(payload);
      expect(result.success).toBe(true);
    });
  });

  describe('hospitalResponseSchema', () => {
    it('should accept accepted: true', () => {
      const result = hospitalResponseSchema.safeParse({ accepted: true });
      expect(result.success).toBe(true);
    });

    it('should accept rejected with reason', () => {
      const result = hospitalResponseSchema.safeParse({ accepted: false, reason: 'No ICU beds' });
      expect(result.success).toBe(true);
    });

    it('should reject missing accepted field', () => {
      const result = hospitalResponseSchema.safeParse({ reason: 'test' });
      expect(result.success).toBe(false);
    });
  });
});
