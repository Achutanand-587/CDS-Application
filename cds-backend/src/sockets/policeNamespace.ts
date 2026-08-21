import { Server, Socket } from 'socket.io';
import { logger } from '../utils/logger';

export const setupPoliceNamespace = (io: Server) => {
  const policeNs = io.of('/police');

  policeNs.use((socket, next) => {
    if (socket.data.user?.role !== 'police') {
      return next(new Error('Unauthorized: Police role required'));
    }
    next();
  });

  policeNs.on('connection', (socket: Socket) => {
    const entityId = socket.data.user?.entityId;
    if (entityId) {
      socket.join(entityId);
      logger.info(`Police connected and joined room: ${entityId}`);
    }

    socket.on('disconnect', () => {
      logger.info(`Police disconnected: ${entityId}`);
    });
  });
};
