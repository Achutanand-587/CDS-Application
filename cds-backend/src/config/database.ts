import mongoose from 'mongoose';
import { env } from './env';
import { logger } from '../utils/logger';

export async function connectDatabase(): Promise<void> {
  try {
    await mongoose.connect(env.MONGODB_URI, {
      maxPoolSize: 10,
      serverSelectionTimeoutMS: 2000,
      socketTimeoutMS: 45000,
    });
    logger.info('✅ MongoDB connected');
  } catch (err) {
    logger.warn('⚠️ MongoDB connection unavailable — server running in standalone mode', { error: (err as Error).message });
  }

  mongoose.connection.on('error', (err) => {
    logger.warn('MongoDB connection issue', { error: err.message });
  });

  mongoose.connection.on('disconnected', () => {
    logger.warn('MongoDB disconnected');
  });
}
