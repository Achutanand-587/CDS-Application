import axios, { AxiosInstance } from 'axios';
import { env } from '../../config/env';
import { logger } from '../../utils/logger';
import {
  Coordinates,
  NormalizedRouteResult,
  RouteCalculationOptions,
} from './routing.types';
import { IRoutingProvider } from './routing.provider';
import {
  RouteNotFoundError,
  RouteProviderUnavailableError,
  RoutingTimeoutError,
} from './routing.errors';
import { GoogleRoutesProvider } from './google-routes.provider';

export class OsrmRoutesProvider implements IRoutingProvider {
  public readonly name = 'osrm_driving';
  private readonly baseUrl: string;
  private readonly httpClient: AxiosInstance;

  constructor(baseUrl?: string) {
    this.baseUrl = baseUrl || env.OSRM_URL || 'http://127.0.0.1:5000';
    this.httpClient = axios.create({
      timeout: env.ROUTE_REQUEST_TIMEOUT_MS,
    });
  }

  async calculateRoute(
    origin: Coordinates,
    destination: Coordinates,
    _options?: RouteCalculationOptions
  ): Promise<NormalizedRouteResult> {
    const url = `${this.baseUrl}/route/v1/driving/${origin.longitude},${origin.latitude};${destination.longitude},${destination.latitude}?overview=full&geometries=polyline&steps=false`;

    try {
      const resp = await this.httpClient.get(url);
      const data = resp.data;

      if (!data || data.code !== 'Ok' || !data.routes || data.routes.length === 0) {
        throw new RouteNotFoundError(
          'No OSRM road route found between origin and destination'
        );
      }

      const route = data.routes[0];
      const distanceMeters = Math.round(route.distance || 0);
      const durationSeconds = Math.round(route.duration || 0);
      const polyline = route.geometry || '';
      const decodedCoordinates = polyline ? GoogleRoutesProvider.decodePolyline(polyline) : [];

      return {
        origin: { latitude: origin.latitude, longitude: origin.longitude },
        destination: { latitude: destination.latitude, longitude: destination.longitude },
        distanceMeters,
        durationSeconds,
        trafficAware: false,
        trafficCondition: 'NORMAL',
        polyline,
        decodedCoordinates,
        summary: 'Road route calculated via OSRM Engine',
        warnings: [],
        calculatedAt: new Date().toISOString(),
      };
    } catch (err: any) {
      if (err.name === 'RouteNotFoundError') throw err;
      if (err.code === 'ECONNABORTED' || err.message?.includes('timeout')) {
        throw new RoutingTimeoutError('OSRM request timed out');
      }
      if (err.response?.status === 404) {
        throw new RouteNotFoundError('Route not found by OSRM');
      }
      logger.warn('[OsrmRoutesProvider] Call failed', { error: err.message });
      throw new RouteProviderUnavailableError(`OSRM service unavailable: ${err.message}`);
    }
  }
}
