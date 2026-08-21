import { Request, Response, NextFunction } from 'express';
import { logger } from '../utils/logger';
import { env } from '../config/env';

export const errorHandler = (err: any, req: Request, res: Response, _next: NextFunction) => {
  logger.error('Unhandled Error:', { error: err.message || String(err) });

  const errorResponse: any = {
    message: 'Internal Server Error',
    code: 'INTERNAL_ERROR',
  };

  if (err.name === 'ZodError') {
    errorResponse.message = 'Validation Error';
    errorResponse.code = 'VALIDATION_ERROR';
    errorResponse.details = err.errors;
    return res.status(400).json({ success: false, error: errorResponse });
  }

  if (err.name === 'ValidationError') {
    errorResponse.message = 'Database Validation Error';
    errorResponse.code = 'DB_VALIDATION_ERROR';
    if (env.NODE_ENV !== 'production') {
      errorResponse.details = err.errors;
    }
    return res.status(400).json({ success: false, error: errorResponse });
  }

  if (err.name === 'JsonWebTokenError' || err.name === 'TokenExpiredError') {
    errorResponse.message = 'Authentication Error';
    errorResponse.code = 'AUTH_ERROR';
    return res.status(401).json({ success: false, error: errorResponse });
  }

  if (env.NODE_ENV !== 'production') {
    errorResponse.details = err.stack;
  }

  return res.status(500).json({ success: false, error: errorResponse });
};
