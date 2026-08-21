import axios, { AxiosInstance, AxiosError } from 'axios';
import { env } from '../../config/env';
import { logger } from '../../utils/logger';
import {
  Coordinates,
  NormalizedRouteResult,
  RouteCalculationOptions,
  TrafficCondition,
} from './routing.types';
import { IRoutingProvider } from './routing.provider';
import {
  InvalidCoordinatesError,
  RouteNotFoundError,
  RouteProviderUnavailableError,
  RoutingRateLimitedError,
  RoutingTimeoutError,
  UnknownProviderError,
} from './routing.errors';

export interface GoogleRoutesProviderConfig {
  apiKey?: string;
  timeoutMs?: number;
  maxRetries?: number;
  apiBaseUrl?: string;
}

export class GoogleRoutesProvider implements IRoutingProvider {
  public readonly name = 'google_routes_v2';
  private readonly apiKey: string;
  private readonly timeoutMs: number;
  private readonly maxRetries: number;
  private readonly apiBaseUrl: string;
  private readonly httpClient: AxiosInstance;

  constructor(config?: GoogleRoutesProviderConfig) {
    this.apiKey =
      config?.apiKey !== undefined
        ? config.apiKey
        : (env.GOOGLE_ROUTES_SERVER_API_KEY || env.GOOGLE_MAPS_API_KEY || '');
    this.timeoutMs = config?.timeoutMs ?? env.ROUTE_REQUEST_TIMEOUT_MS;
    this.maxRetries = config?.maxRetries ?? env.ROUTE_MAX_RETRIES;
    this.apiBaseUrl =
      config?.apiBaseUrl || 'https://routes.googleapis.com/directions/v2:computeRoutes';

    this.httpClient = axios.create({
      timeout: this.timeoutMs,
      headers: {
        'Content-Type': 'application/json',
      },
    });
  }

  async calculateRoute(
    origin: Coordinates,
    destination: Coordinates,
    options?: RouteCalculationOptions
  ): Promise<NormalizedRouteResult> {
    if (!this.apiKey) {
      logger.warn('[GoogleRoutesProvider] No API key configured');
      throw new RouteProviderUnavailableError(
        'Google Routes API key is not configured on the server'
      );
    }

    const payload = {
      origin: {
        location: {
          latLng: {
            latitude: origin.latitude,
            longitude: origin.longitude,
          },
        },
      },
      destination: {
        location: {
          latLng: {
            latitude: destination.latitude,
            longitude: destination.longitude,
          },
        },
      },
      travelMode: options?.travelMode || 'DRIVE',
      routingPreference: options?.routingPreference || 'TRAFFIC_AWARE_OPTIMAL',
      computeAlternativeRoutes: false,
      routeModifiers: {
        avoidTolls: false,
        avoidHighways: false,
        avoidFerries: true,
      },
      languageCode: options?.languageCode || 'en-US',
      units: 'METRIC',
    };

    const headers = {
      'X-Goog-Api-Key': this.apiKey,
      'X-Goog-FieldMask':
        'routes.duration,routes.distanceMeters,routes.polyline.encodedPolyline,routes.description,routes.warnings,routes.staticDuration',
    };

    const responseData = await this.executeWithRetry(async () => {
      const resp = await this.httpClient.post(this.apiBaseUrl, payload, { headers });
      return resp ? resp.data : null;
    });

    if (!responseData || !responseData.routes || responseData.routes.length === 0) {
      throw new RouteNotFoundError(
        'No driving route found between origin and destination'
      );
    }

    const route = responseData.routes[0];
    const durationSeconds = this.parseDurationToSeconds(route.duration);
    const staticDurationSeconds = route.staticDuration
      ? this.parseDurationToSeconds(route.staticDuration)
      : durationSeconds;
    const distanceMeters = Number(route.distanceMeters) || 0;
    const polyline = route.polyline?.encodedPolyline || '';
    const decodedCoordinates = polyline ? GoogleRoutesProvider.decodePolyline(polyline) : [];
    const trafficCondition = this.determineTrafficCondition(durationSeconds, staticDurationSeconds);

    return {
      origin: { latitude: origin.latitude, longitude: origin.longitude },
      destination: { latitude: destination.latitude, longitude: destination.longitude },
      distanceMeters,
      durationSeconds,
      trafficAware: true,
      trafficCondition,
      polyline,
      decodedCoordinates,
      summary: route.description || 'Fastest driving route via road network',
      warnings: route.warnings || [],
      calculatedAt: new Date().toISOString(),
    };
  }

  private async executeWithRetry<T>(fn: () => Promise<T>): Promise<T> {
    let attempt = 0;
    while (attempt <= this.maxRetries) {
      try {
        return await fn();
      } catch (err: any) {
        attempt++;
        const isTransient = this.isTransientError(err);
        if (!isTransient || attempt > this.maxRetries) {
          throw this.mapToRoutingError(err);
        }

        const baseDelayMs = 50;
        const exponentialDelay = baseDelayMs * Math.pow(2, attempt - 1);
        const jitter = Math.random() * 20;
        const totalDelay = exponentialDelay + jitter;

        logger.warn(
          `[GoogleRoutesProvider] Transient error on attempt ${attempt}/${this.maxRetries}, retrying in ${totalDelay.toFixed(0)}ms: ${err.message}`
        );
        await new Promise((resolve) => setTimeout(resolve, totalDelay));
      }
    }
    throw new UnknownProviderError('Retry attempts exhausted');
  }

  private isTransientError(err: any): boolean {
    if (axios.isAxiosError(err) || err?.isAxiosError) {
      if (err.code === 'ECONNABORTED' || err.code === 'ETIMEDOUT' || err.message?.includes('timeout')) {
        return true;
      }
      const status = err.response?.status;
      if (status) {
        return status === 429 || status >= 500;
      }
    }
    return false;
  }

  private mapToRoutingError(err: any): Error {
    if (axios.isAxiosError(err) || err?.isAxiosError) {
      const axiosErr = err as AxiosError<any>;
      const status = axiosErr.response?.status;
      const respData = axiosErr.response?.data;
      const errorMsg =
        respData?.error?.message ||
        respData?.message ||
        axiosErr.message ||
        'Google Routes API error';

      if (axiosErr.code === 'ECONNABORTED' || axiosErr.message?.includes('timeout')) {
        return new RoutingTimeoutError(`Routing request timed out after ${this.timeoutMs}ms`);
      }

      if (status === 400) {
        return new InvalidCoordinatesError(`Google Routes invalid argument: ${errorMsg}`);
      }
      if (status === 403 || status === 401) {
        return new RouteProviderUnavailableError(
          `Google Routes authentication/permission error: ${errorMsg}`
        );
      }
      if (status === 404) {
        return new RouteNotFoundError(`Route not found: ${errorMsg}`);
      }
      if (status === 429) {
        return new RoutingRateLimitedError(`Google Routes quota or rate limit exceeded: ${errorMsg}`);
      }
      if (status && status >= 500) {
        return new RouteProviderUnavailableError(`Google Routes server error (${status}): ${errorMsg}`);
      }
      return new UnknownProviderError(errorMsg);
    }
    return err instanceof Error ? err : new UnknownProviderError(String(err));
  }

  private parseDurationToSeconds(durationStr?: string): number {
    if (!durationStr) return 0;
    const cleaned = durationStr.replace('s', '').trim();
    const parsed = parseFloat(cleaned);
    return isNaN(parsed) ? 0 : Math.round(parsed);
  }

  private determineTrafficCondition(duration: number, staticDuration: number): TrafficCondition {
    if (!staticDuration || staticDuration <= 0 || !duration || duration <= 0) {
      return 'NORMAL';
    }
    const ratio = duration / staticDuration;
    if (ratio <= 1.15) return 'NORMAL';
    if (ratio <= 1.4) return 'MODERATE';
    if (ratio <= 1.8) return 'HEAVY';
    return 'SEVERE';
  }

  public static decodePolyline(encoded: string): [number, number][] {
    if (!encoded) return [];
    const points: [number, number][] = [];
    let index = 0;
    const len = encoded.length;
    let lat = 0;
    let lng = 0;

    while (index < len) {
      let b: number;
      let shift = 0;
      let result = 0;
      do {
        b = encoded.charCodeAt(index++) - 63;
        result |= (b & 0x1f) << shift;
        shift += 5;
      } while (b >= 0x20);
      const dlat = (result & 1) !== 0 ? ~(result >> 1) : result >> 1;
      lat += dlat;

      shift = 0;
      result = 0;
      do {
        b = encoded.charCodeAt(index++) - 63;
        result |= (b & 0x1f) << shift;
        shift += 5;
      } while (b >= 0x20);
      const dlng = (result & 1) !== 0 ? ~(result >> 1) : result >> 1;
      lng += dlng;

      points.push([lat / 1e5, lng / 1e5]);
    }

    return points;
  }
}
