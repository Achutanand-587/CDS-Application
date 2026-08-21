import { Request, Response, NextFunction } from 'express';
import { ingestionService } from '../services/ingestion/ingestionService';

export const handleCrashPayload = async (req: Request, res: Response, next: NextFunction) => {
  try {
    const result = await ingestionService.processCrashPayload(req.body);

    if (result.status === 'ALREADY_PROCESSED') {
      return res.status(200).json({ success: true, status: 'ALREADY_PROCESSED' });
    }

    if (result.status === 'ACCEPTED') {
      return res.status(202).json({ success: true, status: 'ACCEPTED', incidentId: result.incidentId });
    }

    return res.status(400).json({ success: false, message: 'Unknown status' });
  } catch (error) {
    next(error);
  }
};
