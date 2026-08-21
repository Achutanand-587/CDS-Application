import { Server as HttpServer } from 'http';
import { Server, Socket } from 'socket.io';
import jwt from 'jsonwebtoken';
import { env } from './env';
import { logger } from '../utils/logger';

let io: Server | null = null;

export interface AuthenticatedSocket extends Socket {
  data: {
    userId: string;
    role: 'hospital' | 'police' | 'admin';
    entityId: string;
  };
}

export function initSocketServer(httpServer: HttpServer): Server {
  io = new Server(httpServer, {
    cors: {
      origin: env.CORS_ALLOWLIST.split(',').map((s) => s.trim()),
      credentials: true,
    },
    pingInterval: 10000,
    pingTimeout: 5000,
  });

  // JWT auth middleware for all namespaces
  const authMiddleware = (socket: Socket, next: (err?: Error) => void) => {
    const token = socket.handshake.auth?.token || socket.handshake.headers?.authorization?.replace('Bearer ', '');
    if (!token) {
      return next(new Error('Authentication required'));
    }
    try {
      const decoded = jwt.verify(token, env.JWT_SECRET) as {
        userId: string;
        role: string;
        entityId: string;
      };
      socket.data.userId = decoded.userId;
      socket.data.role = decoded.role as 'hospital' | 'police' | 'admin';
      socket.data.entityId = decoded.entityId;
      next();
    } catch {
      next(new Error('Invalid token'));
    }
  };

  // Apply auth to each namespace
  io.of('/hospital').use(authMiddleware);
  io.of('/police').use(authMiddleware);
  io.of('/admin').use(authMiddleware);

  logger.info('✅ Socket.io server initialized');
  return io;
}

export function getIO(): Server {
  if (!io) throw new Error('Socket.io not initialized — call initSocketServer() first');
  return io;
}
