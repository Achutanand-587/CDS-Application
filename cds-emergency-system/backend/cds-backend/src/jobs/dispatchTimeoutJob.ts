import { Incident } from '../models/Incident';
import { dispatchService } from '../services/dispatch/dispatchService';
import { env } from '../config/env';
import { logger } from '../utils/logger';

let intervalId: ReturnType<typeof setInterval> | null = null;

export const startDispatchTimeoutJob = () => {
  if (intervalId) return;

  const pollInterval = env.DISPATCH_POLL_INTERVAL_MS;
  const timeoutDuration = env.DISPATCH_TIMEOUT_MS;

  intervalId = setInterval(async () => {
    try {
      const thresholdTime = new Date(Date.now() - timeoutDuration);

      const timedOutIncidents = await Incident.find({
        status: 'DISPATCHED',
        updatedAt: { $lt: thresholdTime },
      });

      for (const incident of timedOutIncidents) {
        await dispatchService.handleDispatchTimeout(incident._id.toString());
      }
    } catch (error) {
      logger.error('Error in dispatch timeout job', { error: error instanceof Error ? error.message : String(error) });
    }
  }, pollInterval);

  logger.info('Dispatch timeout job started');
};

export const stopDispatchTimeoutJob = () => {
  if (intervalId) {
    clearInterval(intervalId);
    intervalId = null;
    logger.info('Dispatch timeout job stopped');
  }
};
