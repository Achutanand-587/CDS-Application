import { Request, Response } from 'express';
import {
  getHospitalEmergencyRoute,
  getHospitalIncidentRouteByHospitalId,
  getIncidentRoute,
  getRoutingMetrics,
} from '../../src/controllers/routingController';
import { routingService } from '../../src/services/routing';
import { RoutingForbiddenError, RouteNotFoundError } from '../../src/services/routing/routing.errors';

jest.mock('../../src/services/routing', () => ({
  routingService: {
    getHospitalToIncidentRoute: jest.fn(),
    getMetrics: jest.fn(),
  },
}));

describe('RoutingController', () => {
  let mockReq: any;
  let mockRes: any;

  beforeEach(() => {
    jest.clearAllMocks();
    mockRes = {
      status: jest.fn().mockReturnThis(),
      json: jest.fn().mockReturnThis(),
    };
  });

  describe('getHospitalEmergencyRoute', () => {
    it('should return 200 with route data for authenticated hospital', async () => {
      mockReq = {
        user: { entityId: 'hosp-123', role: 'hospital', userId: 'user-1' },
        params: { incidentId: 'inc-999' },
        query: { travelMode: 'DRIVE' },
      };

      const mockRouteDto = {
        incidentId: 'inc-999',
        hospitalId: 'hosp-123',
        hospitalName: 'General Hospital',
        origin: { latitude: 17.43, longitude: 78.40 },
        destination: { latitude: 17.44, longitude: 78.38 },
        route: { distanceMeters: 4200, durationSeconds: 600 },
        cached: false,
      };

      (routingService.getHospitalToIncidentRoute as jest.Mock).mockResolvedValueOnce(mockRouteDto);

      await getHospitalEmergencyRoute(mockReq, mockRes);

      expect(mockRes.status).toHaveBeenCalledWith(200);
      expect(mockRes.json).toHaveBeenCalledWith({
        success: true,
        data: mockRouteDto,
      });
    });

    it('should return 401 if user has no entityId', async () => {
      mockReq = {
        user: { role: 'hospital' },
        params: { incidentId: 'inc-999' },
        query: {},
      };

      await getHospitalEmergencyRoute(mockReq, mockRes);

      expect(mockRes.status).toHaveBeenCalledWith(401);
      expect(mockRes.json).toHaveBeenCalledWith(
        expect.objectContaining({
          success: false,
          error: expect.objectContaining({ code: 'UNAUTHORIZED' }),
        })
      );
    });

    it('should return appropriate status code when service throws RoutingError', async () => {
      mockReq = {
        user: { entityId: 'hosp-123', role: 'hospital' },
        params: { incidentId: 'inc-999' },
        query: {},
      };

      (routingService.getHospitalToIncidentRoute as jest.Mock).mockRejectedValueOnce(
        new RouteNotFoundError('Incident not found')
      );

      await getHospitalEmergencyRoute(mockReq, mockRes);

      expect(mockRes.status).toHaveBeenCalledWith(404);
      expect(mockRes.json).toHaveBeenCalledWith({
        success: false,
        error: {
          code: 'ROUTE_NOT_FOUND',
          message: 'Incident not found',
          isTransient: false,
        },
      });
    });
  });

  describe('getRoutingMetrics', () => {
    it('should return metrics with 200 OK', async () => {
      const mockMetrics = { requestsTotal: 10, successTotal: 9, failureTotal: 1 };
      (routingService.getMetrics as jest.Mock).mockReturnValueOnce(mockMetrics);

      await getRoutingMetrics(mockReq as Request, mockRes as Response);

      expect(mockRes.status).toHaveBeenCalledWith(200);
      expect(mockRes.json).toHaveBeenCalledWith({
        success: true,
        data: mockMetrics,
      });
    });
  });
});
