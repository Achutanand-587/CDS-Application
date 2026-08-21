import { RoutingService } from '../../src/services/routing/routing.service';
import { IRoutingProvider } from '../../src/services/routing/routing.provider';
import { Hospital } from '../../src/models/Hospital';
import { Incident } from '../../src/models/Incident';
import {
  HospitalLocationMissingError,
  InvalidCoordinatesError,
  RouteNotFoundError,
  RoutingForbiddenError,
} from '../../src/services/routing/routing.errors';

jest.mock('../../src/models/Hospital');
jest.mock('../../src/models/Incident');

describe('RoutingService', () => {
  let service: RoutingService;
  let mockProvider: jest.Mocked<IRoutingProvider>;

  const validHospitalId = '507f191e810c19729de860ea';
  const validIncidentId = '507f191e810c19729de860eb';

  const mockHospitalDoc = {
    _id: validHospitalId,
    name: 'Apollo Hospital Jubilee Hills',
    location: {
      type: 'Point',
      coordinates: [78.4072, 17.4326],
    },
  };

  const mockIncidentDoc = {
    _id: validIncidentId,
    incident_hash: '#INC-999',
    status: 'PENDING',
    location: {
      type: 'Point',
      coordinates: [78.3875, 17.4486],
    },
    routing_data: {
      final_list: [validHospitalId],
    },
    accepted_by: null,
  };

  const mockCalculatedRoute = {
    origin: { latitude: 17.4326, longitude: 78.4072 },
    destination: { latitude: 17.4486, longitude: 78.3875 },
    distanceMeters: 4800,
    durationSeconds: 650,
    trafficAware: true,
    trafficCondition: 'NORMAL' as const,
    polyline: '_p~iF~ps|U',
    decodedCoordinates: [[17.4326, 78.4072], [17.4486, 78.3875]] as [number, number][],
    summary: 'via Hitech City Main Rd',
    warnings: [],
    calculatedAt: new Date().toISOString(),
  };

  beforeEach(() => {
    jest.clearAllMocks();
    mockProvider = {
      name: 'mock_test_provider',
      calculateRoute: jest.fn().mockResolvedValue(mockCalculatedRoute),
    };
    service = new RoutingService(mockProvider);
  });

  describe('validateCoordinates', () => {
    it('should accept valid geographic coordinates', () => {
      expect(() => service.validateCoordinates({ latitude: 18.5204, longitude: 73.8567 })).not.toThrow();
      expect(() => service.validateCoordinates({ latitude: -90, longitude: -180 })).not.toThrow();
      expect(() => service.validateCoordinates({ latitude: 90, longitude: 180 })).not.toThrow();
    });

    it('should reject latitude out of bounds', () => {
      expect(() => service.validateCoordinates({ latitude: 90.001, longitude: 73.8567 })).toThrow(
        InvalidCoordinatesError
      );
      expect(() => service.validateCoordinates({ latitude: -91, longitude: 73.8567 })).toThrow(
        InvalidCoordinatesError
      );
    });

    it('should reject longitude out of bounds', () => {
      expect(() => service.validateCoordinates({ latitude: 18.5204, longitude: 180.1 })).toThrow(
        InvalidCoordinatesError
      );
      expect(() => service.validateCoordinates({ latitude: 18.5204, longitude: -181 })).toThrow(
        InvalidCoordinatesError
      );
    });

    it('should reject NaN, null, and non-finite values', () => {
      expect(() => service.validateCoordinates({ latitude: NaN, longitude: 73.8567 })).toThrow(
        InvalidCoordinatesError
      );
      expect(() => service.validateCoordinates({ latitude: 18.5204, longitude: Infinity })).toThrow(
        InvalidCoordinatesError
      );
      expect(() => service.validateCoordinates(null as any)).toThrow(InvalidCoordinatesError);
    });
  });

  describe('getHospitalToIncidentRoute', () => {
    it('should successfully calculate and return normalized route DTO', async () => {
      (Hospital.findById as jest.Mock).mockResolvedValue(mockHospitalDoc);
      (Incident.findById as jest.Mock).mockResolvedValue(mockIncidentDoc);

      const response = await service.getHospitalToIncidentRoute(
        mockHospitalDoc._id,
        mockIncidentDoc._id
      );

      expect(response.hospitalId).toBe(mockHospitalDoc._id);
      expect(response.hospitalName).toBe(mockHospitalDoc.name);
      expect(response.origin.latitude).toBe(17.4326);
      expect(response.origin.longitude).toBe(78.4072);
      expect(response.destination.latitude).toBe(17.4486);
      expect(response.destination.longitude).toBe(78.3875);
      expect(response.route.distanceMeters).toBe(4800);
      expect(response.cached).toBe(false);
      expect(mockProvider.calculateRoute).toHaveBeenCalledTimes(1);
    });

    it('should serve subsequent identical requests from short-lived cache', async () => {
      (Hospital.findById as jest.Mock).mockResolvedValue(mockHospitalDoc);
      (Incident.findById as jest.Mock).mockResolvedValue(mockIncidentDoc);

      const first = await service.getHospitalToIncidentRoute(
        mockHospitalDoc._id,
        mockIncidentDoc._id
      );
      expect(first.cached).toBe(false);
      expect(mockProvider.calculateRoute).toHaveBeenCalledTimes(1);

      const second = await service.getHospitalToIncidentRoute(
        mockHospitalDoc._id,
        mockIncidentDoc._id
      );
      expect(second.cached).toBe(true);
      expect(mockProvider.calculateRoute).toHaveBeenCalledTimes(1);
    });

    it('should throw HospitalLocationMissingError when hospital record not found', async () => {
      (Hospital.findById as jest.Mock).mockResolvedValue(null);
      (Hospital.findOne as jest.Mock).mockResolvedValue(null);

      await expect(
        service.getHospitalToIncidentRoute(validHospitalId, mockIncidentDoc._id)
      ).rejects.toThrow(HospitalLocationMissingError);
    });

    it('should throw RouteNotFoundError when incident not found', async () => {
      (Hospital.findById as jest.Mock).mockResolvedValue(mockHospitalDoc);
      (Incident.findById as jest.Mock).mockResolvedValue(null);
      (Incident.findOne as jest.Mock).mockResolvedValue(null);

      await expect(
        service.getHospitalToIncidentRoute(mockHospitalDoc._id, validIncidentId)
      ).rejects.toThrow(RouteNotFoundError);
    });

    it('should enforce authorization and throw RoutingForbiddenError if incident is accepted by another hospital', async () => {
      (Hospital.findById as jest.Mock).mockResolvedValue(mockHospitalDoc);
      (Incident.findById as jest.Mock).mockResolvedValue({
        ...mockIncidentDoc,
        status: 'ACCEPTED',
        accepted_by: { hospital_id: '507f191e810c19729de86099' },
      });

      await expect(
        service.getHospitalToIncidentRoute(mockHospitalDoc._id, mockIncidentDoc._id, {}, 'hospital')
      ).rejects.toThrow(RoutingForbiddenError);
    });

    it('should track metrics accurately across requests', async () => {
      (Hospital.findById as jest.Mock).mockResolvedValue(mockHospitalDoc);
      (Incident.findById as jest.Mock).mockResolvedValue(mockIncidentDoc);

      await service.getHospitalToIncidentRoute(mockHospitalDoc._id, mockIncidentDoc._id);
      const metrics = service.getMetrics();

      expect(metrics.requestsTotal).toBe(1);
      expect(metrics.successTotal).toBe(1);
      expect(metrics.failureTotal).toBe(0);
      expect(metrics.cacheMisses).toBe(1);
    });
  });
});
