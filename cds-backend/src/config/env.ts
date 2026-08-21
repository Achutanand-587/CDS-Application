import dotenv from 'dotenv';
import { z } from 'zod';

dotenv.config();

const envSchema = z.object({
  PORT: z.coerce.number().default(4000),
  NODE_ENV: z.enum(['development', 'production', 'test']).default('development'),

  MONGODB_URI: z.string().default('mongodb://127.0.0.1:27017/cds_backend'),
  REDIS_URL: z.string().default('redis://127.0.0.1:6379'),

  JWT_SECRET: z.string().min(8),
  JWT_EXPIRES_IN: z.string().default('24h'),
  HMAC_SECRET: z.string().min(8),
  EDGE_API_KEY: z.string().min(8).default('4ee41beafe1290b8eea091ac2d6c1af39d07b8e4bb0d1835e84b6a506d03b1e3'),

  OSRM_URL: z.string().url().default('http://127.0.0.1:5000'),
  GOOGLE_MAPS_API_KEY: z.string().default(''),
  GOOGLE_MAPS_BROWSER_API_KEY: z.string().default(''),
  GOOGLE_ROUTES_SERVER_API_KEY: z.string().default(''),
  GOOGLE_MAP_ID: z.string().default(''),
  ROUTING_PROVIDER: z.enum(['google', 'osrm', 'mock']).default('google'),
  ROUTE_REFRESH_INTERVAL_SECONDS: z.coerce.number().default(30),
  ROUTE_CACHE_TTL_SECONDS: z.coerce.number().default(60),
  ROUTE_REQUEST_TIMEOUT_MS: z.coerce.number().default(5000),
  ROUTE_MAX_RETRIES: z.coerce.number().default(2),

  ROUTING_ALPHA_WEIGHT: z.coerce.number().min(0).max(1).default(0.5),
  ROUTING_LUNA_WEIGHT: z.coerce.number().min(0).max(1).default(0.5),

  CANDIDATE_HOSPITAL_RADIUS_M: z.coerce.number().default(50000),
  CANDIDATE_HOSPITAL_LIMIT: z.coerce.number().default(10),

  DISPATCH_TIMEOUT_MS: z.coerce.number().default(30000),
  DISPATCH_POLL_INTERVAL_MS: z.coerce.number().default(5000),

  CORS_ALLOWLIST: z.string().default('http://localhost:3000,http://localhost:5173'),

  RATE_LIMIT_WINDOW_MS: z.coerce.number().default(60000),
  RATE_LIMIT_MAX_REQUESTS: z.coerce.number().default(100),

  INCIDENT_DEDUP_TTL: z.coerce.number().default(3600),
});

const parsed = envSchema.safeParse(process.env);

if (!parsed.success) {
  console.error('❌ Invalid environment variables:', parsed.error.flatten().fieldErrors);
  process.exit(1);
}

export const env = parsed.data;
