import { Router } from 'express';
import { createHospital, deleteHospital, getHospitalById, getHospitals, updateHospital } from '../controllers/hospitalController';
import {
  getHospitalEmergencyRoute,
  getHospitalIncidentRouteByHospitalId,
  getRoutingMetrics,
} from '../controllers/routingController';
import { authenticateToken, requireRole } from '../middleware/auth';

const router = Router();

// Specialized emergency routing endpoints (must be defined before /:id parameter catches)
router.get('/me/incidents/:incidentId/route', authenticateToken, requireRole('hospital', 'admin'), getHospitalEmergencyRoute);
router.get('/routing/metrics', authenticateToken, requireRole('admin'), getRoutingMetrics);

router.get('/', authenticateToken, getHospitals);
router.get('/:id', authenticateToken, getHospitalById);
router.get('/:id/incidents/:incidentId/route', authenticateToken, getHospitalIncidentRouteByHospitalId);
router.post('/', authenticateToken, requireRole('admin'), createHospital);
router.put('/:id', authenticateToken, requireRole('admin'), updateHospital);
router.delete('/:id', authenticateToken, requireRole('admin'), deleteHospital);

export default router;

