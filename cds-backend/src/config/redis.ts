import Redis from 'ioredis';
import { env } from './env';
import { logger } from '../utils/logger';

let redisClient: Redis | null = null;
let redisPubClient: Redis | null = null;
let redisSubClient: Redis | null = null;

function createClient(label: string): Redis {
  const client = new Redis(env.REDIS_URL, {
    maxRetriesPerRequest: 3,
    retryStrategy(times) {
      const delay = Math.min(times * 200, 5000);
      return delay;
    },
    lazyConnect: true,
  });

  client.on('connect', () => logger.info(`✅ Redis ${label} connected`));
  client.on('error', (err) => logger.error(`Redis ${label} error`, { error: err.message }));

  return client;
}

export async function connectRedis(): Promise<Redis | null> {
  try {
    if (!redisClient) {
      redisClient = createClient('main');
      await redisClient.connect();
    }
    return redisClient;
  } catch (err: any) {
    logger.warn('⚠️ Redis connection unavailable — using in-memory state', { error: err.message });
    return null;
  }
}

export function getRedisClient(): Redis {
  if (!redisClient) throw new Error('Redis not initialized — call connectRedis() first');
  return redisClient;
}

export async function getRedisPubClient(): Promise<Redis> {
  if (!redisPubClient) {
    redisPubClient = createClient('pub');
    await redisPubClient.connect();
  }
  return redisPubClient;
}

export async function getRedisSubClient(): Promise<Redis> {
  if (!redisSubClient) {
    redisSubClient = createClient('sub');
    await redisSubClient.connect();
  }
  return redisSubClient;
}

export async function disconnectRedis(): Promise<void> {
  const clients = [redisClient, redisPubClient, redisSubClient];
  await Promise.all(clients.filter(Boolean).map((c) => c!.quit()));
  redisClient = null;
  redisPubClient = null;
  redisSubClient = null;
}
