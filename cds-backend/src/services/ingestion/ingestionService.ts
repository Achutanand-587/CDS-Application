import { getRedisClient } from '../../config/redis';
import { env } from '../../config/env';
import { logger } from '../../utils/logger';
import { routingOrchestrator } from '../routing/routingOrchestrator';
import { Incident } from '../../models/Incident';

export const ingestionService = {
  async processCrashPayload(payload: any) {
    const redis = getRedisClient();

    const hash = payload.incident_hash;
    if (!hash) throw new Error('Missing incident_hash in payload');

    const dedupKey = `incident:dedup:${hash}`;
    const exists = await redis.get(dedupKey);
    if (exists) {
      return { status: 'ALREADY_PROCESSED' as const, incidentId: null };
    }

    await redis.set(dedupKey, '1', 'EX', env.INCIDENT_DEDUP_TTL);

    const incident = await Incident.create({
      incident_hash: payload.incident_hash,
      device_id: payload.device_id,
      timestamp: payload.timestamp || new Date(),
      location: payload.location,
      telemetry: payload.telemetry,
      passengers: payload.passengers || [],
      status: 'PENDING',
    });

    const incidentId = incident._id.toString();

    // Trigger routing pipeline asynchronously
    setImmediate(() => {
      routingOrchestrator.processIncident(incidentId).catch((err: Error) => {
        logger.error('Error in routing pipeline', { error: err.message, incidentId });
      });
    });

    return { status: 'ACCEPTED' as const, incidentId };
  },
};
