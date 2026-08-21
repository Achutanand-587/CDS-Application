import { Incident } from '../models/Incident';
import { logger } from '../utils/logger';
import { getIO } from '../config/socket';

let intervalId: ReturnType<typeof setInterval> | null = null;

export const startStaleIncidentCleanupJob = () => {
  if (intervalId) return;

  const pollInterval = 30 * 60 * 1000; // 30 minutes
  const staleDuration = 60 * 60 * 1000; // 1 hour

  intervalId = setInterval(async () => {
    try {
      const thresholdTime = new Date(Date.now() - staleDuration);

      const staleIncidents = await Incident.find({
        status: 'PENDING',
        createdAt: { $lt: thresholdTime },
      });

      for (const incident of staleIncidents) {
        incident.status = 'ESCALATED';
        await incident.save();

        try {
          const io = getIO();
          io.of('/admin').emit('incident:escalate', { incidentId: incident._id });
        } catch (ioError) {
          logger.error('Error emitting incident:escalate from cleanup job', {
            error: ioError instanceof Error ? ioError.message : String(ioError),
          });
        }
      }

      if (staleIncidents.length > 0) {
        logger.info(`Escalated ${staleIncidents.length} stale incidents`);
      }
    } catch (error) {
      logger.error('Error in stale incident cleanup job', {
        error: error instanceof Error ? error.message : String(error),
      });
    }
  }, pollInterval);

  logger.info('Stale incident cleanup job started');
};

export const stopStaleIncidentCleanupJob = () => {
  if (intervalId) {
    clearInterval(intervalId);
    intervalId = null;
    logger.info('Stale incident cleanup job stopped');
  }
};
