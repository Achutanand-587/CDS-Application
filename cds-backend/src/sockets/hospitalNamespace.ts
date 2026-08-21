import { Server, Socket } from 'socket.io';
import { logger } from '../utils/logger';

export const setupHospitalNamespace = (io: Server) => {
  const hospitalNs = io.of('/hospital');

  hospitalNs.use((socket, next) => {
    // Assuming socket.data is populated with user info by some auth middleware earlier
    if (socket.data.user?.role !== 'hospital') {
      return next(new Error('Unauthorized: Hospital role required'));
    }
    next();
  });

  hospitalNs.on('connection', (socket: Socket) => {
    const entityId = socket.data.user?.entityId;
    if (entityId) {
      socket.join(entityId);
      logger.info(`Hospital connected and joined room: ${entityId}`);
    }

    socket.on('disconnect', () => {
      logger.info(`Hospital disconnected: ${entityId}`);
    });
  });
};
