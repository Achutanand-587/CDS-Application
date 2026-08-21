import { Router } from 'express';
import { getActiveIncidents, getIncidentById, handleHospitalResponse } from '../controllers/incidentController';
import { getIncidentRoute } from '../controllers/routingController';
import { authenticateToken, requireRole } from '../middleware/auth';

const router = Router();

router.get('/', authenticateToken, getActiveIncidents);
router.get('/:id', authenticateToken, getIncidentById);
router.get('/:id/route', authenticateToken, getIncidentRoute);
router.post('/:id/respond', authenticateToken, requireRole('hospital'), handleHospitalResponse);

export default router;

