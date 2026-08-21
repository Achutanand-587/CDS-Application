import { Request, Response, NextFunction } from 'express';
import jwt from 'jsonwebtoken';
import { env } from '../config/env';

declare global {
  namespace Express {
    interface Request {
      user?: {
        userId: string;
        role: string;
        entityId: string;
      };
    }
  }
}

export const authenticateToken = (req: Request, res: Response, next: NextFunction) => {
  const authHeader = req.headers['authorization'];
  const token = authHeader && authHeader.split(' ')[1];

  if (!token) return res.status(401).json({ success: false, error: { message: 'Authentication required' } });

  try {
    const decoded = jwt.verify(token, env.JWT_SECRET) as { userId: string; role: string; entityId: string };
    req.user = decoded;
    next();
  } catch {
    return res.status(403).json({ success: false, error: { message: 'Invalid or expired token' } });
  }
};

export const requireRole = (...roles: string[]) => {
  return (req: Request, res: Response, next: NextFunction) => {
    if (!req.user || !roles.includes(req.user.role)) {
      return res.status(403).json({ success: false, error: { message: 'Insufficient permissions' } });
    }
    next();
  };
};
