import { Request, Response } from 'express';
import { Incident } from '../models/Incident';
import { dispatchService } from '../services/dispatch/dispatchService';
import { hospitalResponseSchema } from './validators';

interface AuthenticatedRequest extends Request {
  user?: {
    entityId: string;
    role: string;
    userId: string;
  };
}

export const getActiveIncidents = async (req: Request, res: Response) => {
  try {
    const page = parseInt(req.query.page as string) || 1;
    const limit = parseInt(req.query.limit as string) || 20;
    const skip = (page - 1) * limit;

    const incidents = await Incident.find({ status: { $ne: 'RESOLVED' } })
      .skip(skip)
      .limit(limit);

    return res.json(incidents);
  } catch (error) {
    return res.status(500).json({ error: 'Internal server error' });
  }
};

export const getIncidentById = async (req: Request, res: Response) => {
  try {
    const incident = await Incident.findById(req.params.id as string);
    if (!incident) {
      return res.status(404).json({ error: 'Incident not found' });
    }
    return res.json(incident);
  } catch (error) {
    return res.status(500).json({ error: 'Internal server error' });
  }
};

export const handleHospitalResponse = async (req: AuthenticatedRequest, res: Response) => {
  try {
    const validationResult = hospitalResponseSchema.safeParse(req.body);
    if (!validationResult.success) {
      return res.status(400).json({ error: validationResult.error.errors });
    }

    if (!req.user || !req.user.entityId) {
      return res.status(403).json({ error: 'Unauthorized: No entity ID found' });
    }

    const hospitalId = req.user.entityId;
    const { accepted, reason } = validationResult.data;

    const updatedIncident = await dispatchService.handleHospitalResponse(
      req.params.id as string,
      hospitalId,
      accepted,
      reason
    );

    return res.status(200).json({ success: true, status: updatedIncident.status });
  } catch (error) {
    return res.status(500).json({ error: 'Internal server error' });
  }
};
