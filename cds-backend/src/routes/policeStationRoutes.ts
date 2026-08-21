import { Router } from 'express';
import { createStation, deleteStation, getStationById, getStations, updateStation } from '../controllers/policeStationController';
import { authenticateToken, requireRole } from '../middleware/auth';

const router = Router();

router.get('/', authenticateToken, getStations);
router.get('/:id', authenticateToken, getStationById);
router.post('/', authenticateToken, requireRole('admin'), createStation);
router.put('/:id', authenticateToken, requireRole('admin'), updateStation);
router.delete('/:id', authenticateToken, requireRole('admin'), deleteStation);

export default router;
