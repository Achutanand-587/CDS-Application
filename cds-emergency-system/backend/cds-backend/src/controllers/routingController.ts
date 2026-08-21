import { Request, Response } from 'express';
import { routingService } from '../services/routing';
import { RoutingError } from '../services/routing/routing.errors';
import { logger } from '../utils/logger';

interface AuthenticatedRequest extends Request {
  user?: {
    userId: string;
    role: string;
    entityId: string;
  };
}

/**
 * Controller to get fastest emergency route from authenticated hospital to an incident.
 * GET /api/v1/hospitals/me/incidents/:incidentId/route
 */
export const getHospitalEmergencyRoute = async (req: AuthenticatedRequest, res: Response) => {
  try {
    const hospitalId = req.user?.entityId;
    const incidentId = Array.isArray(req.params.incidentId) ? req.params.incidentId[0] : req.params.incidentId;
    const userRole = req.user?.role || 'hospital';

    if (!hospitalId) {
      return res.status(401).json({
        success: false,
        error: {
          code: 'UNAUTHORIZED',
          message: 'No hospital entity associated with this authenticated session',
        },
      });
    }

    const { travelMode, routingPreference } = req.query;
    const options = {
      travelMode: travelMode as any,
      routingPreference: routingPreference as any,
    };

    const routeData = await routingService.getHospitalToIncidentRoute(
      hospitalId,
      incidentId as string,
      options,
      userRole
    );

    return res.status(200).json({
      success: true,
      data: routeData,
    });
  } catch (error: any) {
    if (error instanceof RoutingError) {
      return res.status(error.statusCode).json({
        success: false,
        error: {
          code: error.code,
          message: error.message,
          isTransient: error.isTransient,
        },
      });
    }

    logger.error('[RoutingController] Unexpected routing error', { error: error.message });
    return res.status(500).json({
      success: false,
      error: {
        code: 'INTERNAL_SERVER_ERROR',
        message: 'Internal server error while calculating emergency route',
      },
    });
  }
};

/**
 * Controller to get emergency route specifying a hospital ID (admin or authorized operator).
 * GET /api/v1/hospitals/:id/incidents/:incidentId/route
 */
export const getHospitalIncidentRouteByHospitalId = async (
  req: AuthenticatedRequest,
  res: Response
) => {
  try {
    const hospitalId = Array.isArray(req.params.id) ? req.params.id[0] : req.params.id;
    const incidentId = Array.isArray(req.params.incidentId) ? req.params.incidentId[0] : req.params.incidentId;
    const userRole = req.user?.role || 'hospital';

    // Non-admin can only request for their own entityId
    if (userRole !== 'admin' && req.user?.entityId !== hospitalId) {
      return res.status(403).json({
        success: false,
        error: {
          code: 'FORBIDDEN',
          message: 'Cannot request route on behalf of another hospital organization',
        },
      });
    }

    const { travelMode, routingPreference } = req.query;
    const options = {
      travelMode: travelMode as any,
      routingPreference: routingPreference as any,
    };

    const routeData = await routingService.getHospitalToIncidentRoute(
      hospitalId as string,
      incidentId as string,
      options,
      userRole
    );

    return res.status(200).json({
      success: true,
      data: routeData,
    });
  } catch (error: any) {
    if (error instanceof RoutingError) {
      return res.status(error.statusCode).json({
        success: false,
        error: {
          code: error.code,
          message: error.message,
          isTransient: error.isTransient,
        },
      });
    }

    logger.error('[RoutingController] Unexpected error in getHospitalIncidentRouteByHospitalId', {
      error: error.message,
    });
    return res.status(500).json({
      success: false,
      error: {
        code: 'INTERNAL_SERVER_ERROR',
        message: 'Internal server error while calculating emergency route',
      },
    });
  }
};

/**
 * Controller to get route for an incident directly using authenticated hospital context.
 * GET /api/v1/incidents/:id/route
 */
export const getIncidentRoute = async (req: AuthenticatedRequest, res: Response) => {
  try {
    const hospitalId = req.user?.entityId;
    const incidentId = Array.isArray(req.params.id) ? req.params.id[0] : req.params.id;
    const userRole = req.user?.role || 'hospital';

    if (!hospitalId) {
      return res.status(401).json({
        success: false,
        error: {
          code: 'UNAUTHORIZED',
          message: 'Hospital identity required to compute dispatch route',
        },
      });
    }

    const routeData = await routingService.getHospitalToIncidentRoute(
      hospitalId,
      incidentId as string,
      {},
      userRole
    );

    return res.status(200).json({
      success: true,
      data: routeData,
    });
  } catch (error: any) {
    if (error instanceof RoutingError) {
      return res.status(error.statusCode).json({
        success: false,
        error: {
          code: error.code,
          message: error.message,
          isTransient: error.isTransient,
        },
      });
    }

    return res.status(500).json({
      success: false,
      error: {
        code: 'INTERNAL_SERVER_ERROR',
        message: 'Internal server error while calculating route',
      },
    });
  }
};

/**
 * Controller to get real-time routing metrics & observability statistics.
 * GET /api/v1/hospitals/routing/metrics
 */
export const getRoutingMetrics = async (_req: Request, res: Response) => {
  return res.status(200).json({
    success: true,
    data: routingService.getMetrics(),
  });
};
