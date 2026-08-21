import { Server, Socket } from 'socket.io';
import { logger } from '../utils/logger';

export const setupAdminNamespace = (io: Server) => {
  const adminNs = io.of('/admin');

  adminNs.use((socket, next) => {
    if (socket.data.user?.role !== 'admin') {
      return next(new Error('Unauthorized: Admin role required'));
    }
    next();
  });

  adminNs.on('connection', (socket: Socket) => {
    socket.join('admin');
    logger.info('Admin connected and joined admin room');

    socket.on('disconnect', () => {
      logger.info('Admin disconnected');
    });
  });
};
