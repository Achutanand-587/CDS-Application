import { Request, Response, NextFunction } from 'express';
import { env } from '../config/env';
import { verifyHmac } from '../utils/hmac';

export const hmacVerify = (req: Request, res: Response, next: NextFunction) => {
  const signature = req.headers['x-hmac-signature'];

  if (!signature) {
    return res.status(401).json({ success: false, error: { message: 'Missing HMAC signature' } });
  }

  const rawBody = (req as any).rawBody;
  if (!rawBody) {
    return res.status(500).json({ success: false, error: { message: 'Raw body missing for HMAC verification' } });
  }

  const payload = typeof rawBody === 'string' ? rawBody : rawBody.toString('utf8');
  const isValid = verifyHmac(payload, signature as string, env.HMAC_SECRET);

  if (!isValid) {
    return res.status(403).json({ success: false, error: { message: 'Invalid HMAC signature' } });
  }

  next();
};
