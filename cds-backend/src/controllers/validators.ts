import { z } from 'zod';

export const crashPayloadSchema = z.object({
  device_id: z.string(),
  incident_hash: z.string(),
  timestamp: z.union([z.string(), z.date()]),
  location: z.object({
    type: z.literal('Point'),
    coordinates: z.tuple([z.number(), z.number()])
  }),
  telemetry: z.object({
    speed_kmh: z.number(),
    airbag_deployed: z.boolean()
  }),
  passengers: z.array(z.object({
    name: z.string(),
    age: z.number(),
    blood_group: z.string(),
    emergency_contact: z.string(),
    medical_conditions: z.array(z.string())
  }))
});

export const hospitalResponseSchema = z.object({
  accepted: z.boolean(),
  reason: z.string().optional()
});

export const hospitalSchema = z.object({
  name: z.string(),
  location: z.object({
    type: z.literal('Point'),
    coordinates: z.tuple([z.number(), z.number()])
  }),
  capacity: z.object({
    icu_beds: z.number(),
    general_beds: z.number()
  }),
  contact: z.string(),
  active: z.boolean().optional()
});

export const policeStationSchema = z.object({
  name: z.string(),
  location: z.object({
    type: z.literal('Point'),
    coordinates: z.tuple([z.number(), z.number()])
  }),
  jurisdiction: z.string(),
  contact: z.string()
});

export const loginSchema = z.object({
  email: z.string().email(),
  password: z.string().min(6)
});

export const registerSchema = z.object({
  email: z.string().email(),
  password: z.string().min(6),
  role: z.enum(['admin', 'hospital', 'police']),
  entity_id: z.string().optional()
});
