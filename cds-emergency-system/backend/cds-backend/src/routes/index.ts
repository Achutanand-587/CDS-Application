import { Application, Router } from 'express';
import telemetryRoutes from './telemetryRoutes';
import incidentRoutes from './incidentRoutes';
import hospitalRoutes from './hospitalRoutes';
import policeStationRoutes from './policeStationRoutes';
import authRoutes from './authRoutes';

const router = Router();

router.use('/api/v1/telemetry', telemetryRoutes);
router.use('/api/v1/incidents', incidentRoutes);
router.use('/api/v1/hospitals', hospitalRoutes);
router.use('/api/v1/police-stations', policeStationRoutes);
router.use('/api/v1/auth', authRoutes);

export function mountRoutes(app: Application): void {
  app.use(router);
}

export default router;
