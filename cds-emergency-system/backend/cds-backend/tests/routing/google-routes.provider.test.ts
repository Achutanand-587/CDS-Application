import axios from 'axios';
import { GoogleRoutesProvider } from '../../src/services/routing/google-routes.provider';
import {
  InvalidCoordinatesError,
  RouteNotFoundError,
  RouteProviderUnavailableError,
  RoutingRateLimitedError,
  RoutingTimeoutError,
} from '../../src/services/routing/routing.errors';

jest.mock('axios');
const mockedAxios = axios as jest.Mocked<typeof axios>;

describe('GoogleRoutesProvider', () => {
  let provider: GoogleRoutesProvider;
  let mockHttpClient: any;

  beforeEach(() => {
    jest.clearAllMocks();
    mockHttpClient = {
      post: jest.fn(),
    };
    (mockedAxios.create as jest.Mock).mockReturnValue(mockHttpClient);
    (mockedAxios.isAxiosError as unknown as jest.Mock) = jest.fn((err: any) => Boolean(err?.isAxiosError));
    provider = new GoogleRoutesProvider({
      apiKey: 'test-google-api-key-12345',
      timeoutMs: 3000,
      maxRetries: 1,
    });
  });

  describe('decodePolyline', () => {
    it('should correctly decode a known polyline string into coordinates', () => {
      const encoded = '_p~iF~ps|U_ulLnnqC_mqNvxq' + String.fromCharCode(96) + '@';
      const decoded = GoogleRoutesProvider.decodePolyline(encoded);
      expect(decoded.length).toBe(3);
      expect(decoded[0][0]).toBeCloseTo(38.5, 4);
      expect(decoded[0][1]).toBeCloseTo(-120.2, 4);
      expect(decoded[1][0]).toBeCloseTo(40.7, 4);
      expect(decoded[1][1]).toBeCloseTo(-120.95, 4);
      expect(decoded[2][0]).toBeCloseTo(43.252, 4);
      expect(decoded[2][1]).toBeCloseTo(-126.453, 4);
    });

    it('should return empty array for empty or missing string', () => {
      expect(GoogleRoutesProvider.decodePolyline('')).toEqual([]);
    });
  });

  describe('calculateRoute', () => {
    const origin = { latitude: 17.4326, longitude: 78.4072 };
    const destination = { latitude: 17.4486, longitude: 78.3875 };

    it('should construct valid v2 computeRoutes request and parse response', async () => {
      mockHttpClient.post.mockResolvedValueOnce({
        data: {
          routes: [
            {
              duration: '780s',
              staticDuration: '700s',
              distanceMeters: 5400,
              description: 'Fastest route via Road 36',
              polyline: {
                encodedPolyline: '_p~iF~ps|U_ulLnnqC',
              },
            },
          ],
        },
      });

      const result = await provider.calculateRoute(origin, destination);

      expect(result.distanceMeters).toBe(5400);
      expect(result.durationSeconds).toBe(780);
      expect(result.trafficAware).toBe(true);
      expect(result.trafficCondition).toBe('NORMAL');
      expect(result.summary).toBe('Fastest route via Road 36');
      expect(result.decodedCoordinates.length).toBe(2);
      expect(mockHttpClient.post).toHaveBeenCalledTimes(1);

      const [url, payload, config] = mockHttpClient.post.mock.calls[0];
      expect(url).toContain('/directions/v2:computeRoutes');
      expect(payload.origin.location.latLng.latitude).toBe(17.4326);
      expect(payload.destination.location.latLng.latitude).toBe(17.4486);
      expect(payload.travelMode).toBe('DRIVE');
      expect(payload.routingPreference).toBe('TRAFFIC_AWARE_OPTIMAL');
      expect(config.headers['X-Goog-Api-Key']).toBe('test-google-api-key-12345');
    });

    it('should classify heavy traffic correctly when duration exceeds staticDuration significantly', async () => {
      mockHttpClient.post.mockResolvedValueOnce({
        data: {
          routes: [
            {
              duration: '1200s',
              staticDuration: '700s',
              distanceMeters: 5400,
              polyline: { encodedPolyline: '' },
            },
          ],
        },
      });

      const result = await provider.calculateRoute(origin, destination);
      expect(result.trafficCondition).toBe('HEAVY');
    });

    it('should throw RouteNotFoundError if no routes are returned', async () => {
      mockHttpClient.post.mockResolvedValueOnce({
        data: { routes: [] },
      });

      await expect(provider.calculateRoute(origin, destination)).rejects.toThrow(RouteNotFoundError);
    });

    it('should throw RouteProviderUnavailableError if API key is missing', async () => {
      const emptyKeyProvider = new GoogleRoutesProvider({ apiKey: '' });
      await expect(emptyKeyProvider.calculateRoute(origin, destination)).rejects.toThrow(
        RouteProviderUnavailableError
      );
    });

    it('should throw InvalidCoordinatesError on 400 response from Google', async () => {
      const err = new Error('Bad Request') as any;
      err.isAxiosError = true;
      err.response = { status: 400, data: { error: { message: 'Invalid latitude value' } } };
      mockHttpClient.post.mockRejectedValueOnce(err);

      await expect(provider.calculateRoute(origin, destination)).rejects.toThrow(
        InvalidCoordinatesError
      );
    });

    it('should throw RoutingRateLimitedError on 429 response from Google after retries', async () => {
      const err = new Error('Too Many Requests') as any;
      err.isAxiosError = true;
      err.response = { status: 429, data: { error: { message: 'Resource exhausted' } } };
      mockHttpClient.post.mockRejectedValue(err);

      await expect(provider.calculateRoute(origin, destination)).rejects.toThrow(
        RoutingRateLimitedError
      );
    });

    it('should throw RoutingTimeoutError on connection timeout', async () => {
      const err = new Error('timeout of 3000ms exceeded') as any;
      err.isAxiosError = true;
      err.code = 'ECONNABORTED';
      mockHttpClient.post.mockRejectedValue(err);

      await expect(provider.calculateRoute(origin, destination)).rejects.toThrow(
        RoutingTimeoutError
      );
    });
  });
});
