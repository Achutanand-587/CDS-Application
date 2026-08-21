import { Router, Request, Response, NextFunction } from 'express';
import { handleCrashPayload } from '../controllers/telemetryController';
import { hmacVerify } from '../middleware/hmacVerify';
import { apiRateLimiter } from '../middleware/rateLimiter';
import { crashPayloadSchema } from '../controllers/validators';

const router = Router();

// Inline Zod validation middleware
const validateCrashPayload = (req: Request, res: Response, next: NextFunction) => {
  const result = crashPayloadSchema.safeParse(req.body);
  if (!result.success) {
    return res.status(400).json({ success: false, error: { message: 'Validation Error', details: result.error.errors } });
  }
  next();
};

router.post(
  '/crash',
  hmacVerify,
  apiRateLimiter,
  validateCrashPayload,
  handleCrashPayload
);

export default router;
