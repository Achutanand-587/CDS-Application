import http from 'http';
import express from 'express';
import cors from 'cors';
import helmet from 'helmet';
import { env } from './config/env';
import { connectDatabase } from './config/database';
import { connectRedis } from './config/redis';
import { initSocketServer } from './config/socket';
import { setupSocketNamespaces } from './sockets';
import mountRoutes from './routes';
import { errorHandler } from './middleware/errorHandler';
import { logger } from './utils/logger';
import { startAllJobs } from './jobs';

async function bootstrap(): Promise<void> {
  const app = express();
  const httpServer = http.createServer(app);

  // --- Global middleware ---
  app.use(helmet());
  app.use(cors({
    origin: env.CORS_ALLOWLIST.split(',').map((s) => s.trim()),
    credentials: true,
  }));

  // Capture raw body for HMAC verification, then parse JSON
  app.use(express.json({
    verify: (req: any, _res, buf) => {
      req.rawBody = buf.toString('utf8');
    },
  }));

  // --- Health check ---
  app.get('/health', (_req, res) => {
    res.json({ status: 'ok', uptime: process.uptime() });
  });

  // --- Mount API routes ---
  app.use(mountRoutes);

  // --- Global error handler (must be last middleware) ---
  app.use(errorHandler);

  // --- Connect to external services ---
  await connectDatabase();
  await connectRedis();

  // --- Socket.io ---
  const io = initSocketServer(httpServer);
  setupSocketNamespaces(io);

  // --- Background jobs ---
  startAllJobs();

  // --- Start server ---
  httpServer.listen(env.PORT, () => {
    logger.info(`🚀 CDS Backend running on port ${env.PORT} [${env.NODE_ENV}]`);
  });

  // --- Graceful shutdown ---
  const shutdown = async (signal: string) => {
    logger.info(`${signal} received — shutting down gracefully`);
    httpServer.close();
    process.exit(0);
  };

  process.on('SIGTERM', () => shutdown('SIGTERM'));
  process.on('SIGINT', () => shutdown('SIGINT'));
}

bootstrap().catch((err) => {
  logger.error('Fatal bootstrap error', { error: (err as Error).message });
  process.exit(1);
});
