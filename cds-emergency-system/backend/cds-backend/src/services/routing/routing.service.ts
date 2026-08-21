import { Types } from 'mongoose';
import { env } from '../../config/env';
import { Hospital } from '../../models/Hospital';
import { Incident } from '../../models/Incident';
import { logger } from '../../utils/logger';
import {
  Coordinates,
  NormalizedRouteResult,
  RouteCalculationOptions,
  RouteMetricRecord,
  RouteResponseDTO,
} from './routing.types';
import { IRoutingProvider } from './routing.provider';
import { GoogleRoutesProvider } from './google-routes.provider';
import { OsrmRoutesProvider } from './osrm-routes.provider';
import {
  AccidentLocationMissingError,
  HospitalLocationMissingError,
  InvalidCoordinatesError,
  RouteNotFoundError,
  RoutingForbiddenError,
  RoutingUnauthorizedError,
} from './routing.errors';

interface CacheEntry {
  data: NormalizedRouteResult;
  expiresAt: number;
}

export class RoutingService {
  private provider: IRoutingProvider;
  private cache: Map<string, CacheEntry> = new Map();
  private metrics = {
    requestsTotal: 0,
    successTotal: 0,
    failureTotal: 0,
    cacheHits: 0,
    cacheMisses: 0,
    lastLatencyMs: 0,
    totalLatencyMs: 0,
  };

  constructor(customProvider?: IRoutingProvider) {
    if (customProvider) {
      this.provider = customProvider;
    } else if (env.ROUTING_PROVIDER === 'osrm') {
      this.provider = new OsrmRoutesProvider();
    } else {
      this.provider = new GoogleRoutesProvider();
    }
  }

  public setProvider(provider: IRoutingProvider): void {
    this.provider = provider;
  }

  public getProviderName(): string {
    return this.provider.name;
  }

  public validateCoordinates(coords: Coordinates): void {
    if (!coords || typeof coords !== 'object') {
      throw new InvalidCoordinatesError('Coordinates must be an object with latitude and longitude');
    }
    const { latitude, longitude } = coords;

    if (
      typeof latitude !== 'number' ||
      typeof longitude !== 'number' ||
      isNaN(latitude) ||
      isNaN(longitude) ||
      !isFinite(latitude) ||
      !isFinite(longitude)
    ) {
      throw new InvalidCoordinatesError(`Coordinates contains NaN, null, or non-finite values: [${latitude}, ${longitude}]`);
    }

    if (latitude < -90 || latitude > 90) {
      throw new InvalidCoordinatesError(`Latitude must be between -90 and 90 degrees. Received: ${latitude}`);
    }

    if (longitude < -180 || longitude > 180) {
      throw new InvalidCoordinatesError(`Longitude must be between -180 and 180 degrees. Received: ${longitude}`);
    }
  }

  public async getHospitalToIncidentRoute(
    hospitalIdentifier: string,
    incidentIdentifier: string,
    options?: RouteCalculationOptions,
    userRole = 'hospital'
  ): Promise<RouteResponseDTO> {
    const startTime = Date.now();
    this.metrics.requestsTotal++;

    if (!hospitalIdentifier) {
      this.recordFailure(hospitalIdentifier, incidentIdentifier, 'HOSPITAL_IDENTIFIER_MISSING', startTime);
      throw new RoutingUnauthorizedError('Missing hospital entity identification in session');
    }

    if (!incidentIdentifier) {
      this.recordFailure(hospitalIdentifier, incidentIdentifier, 'INCIDENT_IDENTIFIER_MISSING', startTime);
      throw new InvalidCoordinatesError('Incident identifier is required');
    }

    // 1. Resolve Hospital from Database
    const hospital = await this.resolveHospital(hospitalIdentifier);
    if (!hospital) {
      this.recordFailure(hospitalIdentifier, incidentIdentifier, 'HOSPITAL_NOT_FOUND', startTime);
      throw new HospitalLocationMissingError(`Hospital record not found for id: ${hospitalIdentifier}`);
    }

    const hospitalCoords = this.extractCoordinatesFromGeoJSON(hospital.location);
    if (!hospitalCoords) {
      this.recordFailure(hospitalIdentifier, incidentIdentifier, 'HOSPITAL_LOCATION_MISSING', startTime);
      throw new HospitalLocationMissingError(`Hospital "${hospital.name}" has no valid GPS coordinates configured`);
    }
    this.validateCoordinates(hospitalCoords);

    // 2. Resolve Incident from Database & Validate Authorization
    const incident = await this.resolveIncident(incidentIdentifier);
    if (!incident) {
      this.recordFailure(hospitalIdentifier, incidentIdentifier, 'INCIDENT_NOT_FOUND', startTime);
      throw new RouteNotFoundError(`Emergency incident not found for id: ${incidentIdentifier}`);
    }

    const accidentCoords = this.extractCoordinatesFromGeoJSON(incident.location);
    if (!accidentCoords) {
      this.recordFailure(hospitalIdentifier, incidentIdentifier, 'ACCIDENT_LOCATION_MISSING', startTime);
      throw new AccidentLocationMissingError(`Incident ${incident.incident_hash || incident._id} has no valid GPS coordinates`);
    }
    this.validateCoordinates(accidentCoords);

    // 3. Enforce Server-Side Authorization
    this.verifyHospitalAuthorization(hospital._id.toString(), incident, userRole);

    // 4. Cache Lookup
    const cacheKey = this.buildCacheKey(hospital._id.toString(), incident._id.toString(), accidentCoords, options);
    const cachedResult = this.getFromCache(cacheKey);

    if (cachedResult) {
      this.metrics.cacheHits++;
      this.metrics.successTotal++;
      this.logAuditEvent({
        incidentId: incident._id.toString(),
        hospitalId: hospital._id.toString(),
        provider: this.provider.name,
        status: 'CACHE_HIT',
        latencyMs: Date.now() - startTime,
        timestamp: new Date().toISOString(),
      });

      return {
        incidentId: incident._id.toString(),
        incidentHash: incident.incident_hash,
        hospitalId: hospital._id.toString(),
        hospitalName: hospital.name,
        origin: hospitalCoords,
        destination: accidentCoords,
        route: cachedResult,
        calculatedAt: cachedResult.calculatedAt,
        cached: true,
      };
    }

    this.metrics.cacheMisses++;

    // 5. Calculate Route with Provider
    try {
      const routeResult = await this.provider.calculateRoute(hospitalCoords, accidentCoords, options);
      const latency = Date.now() - startTime;
      this.metrics.successTotal++;
      this.metrics.lastLatencyMs = latency;
      this.metrics.totalLatencyMs += latency;

      // Save to Cache
      this.saveToCache(cacheKey, routeResult);

      this.logAuditEvent({
        incidentId: incident._id.toString(),
        hospitalId: hospital._id.toString(),
        provider: this.provider.name,
        status: 'SUCCESS',
        latencyMs: latency,
        timestamp: new Date().toISOString(),
      });

      return {
        incidentId: incident._id.toString(),
        incidentHash: incident.incident_hash,
        hospitalId: hospital._id.toString(),
        hospitalName: hospital.name,
        origin: hospitalCoords,
        destination: accidentCoords,
        route: routeResult,
        calculatedAt: routeResult.calculatedAt,
        cached: false,
      };
    } catch (error: any) {
      this.recordFailure(hospital._id.toString(), incident._id.toString(), error.message, startTime);
      throw error;
    }
  }

  private async resolveHospital(idOrEntityId: string): Promise<any> {
    try {
      if (Types.ObjectId.isValid(idOrEntityId)) {
        const byId = await Hospital.findById(idOrEntityId);
        if (byId) return byId;
      }
      return await Hospital.findOne({
        $or: [
          { _id: Types.ObjectId.isValid(idOrEntityId) ? new Types.ObjectId(idOrEntityId) : null },
          { name: new RegExp(idOrEntityId, 'i') },
        ],
      });
    } catch (_err) {
      return null;
    }
  }

  private async resolveIncident(idOrHash: string): Promise<any> {
    try {
      if (Types.ObjectId.isValid(idOrHash)) {
        const byId = await Incident.findById(idOrHash);
        if (byId) return byId;
      }
      return await Incident.findOne({
        $or: [
          { _id: Types.ObjectId.isValid(idOrHash) ? new Types.ObjectId(idOrHash) : null },
          { incident_hash: idOrHash },
        ],
      });
    } catch (_err) {
      return null;
    }
  }

  private extractCoordinatesFromGeoJSON(location: any): Coordinates | null {
    if (!location || !location.coordinates || !Array.isArray(location.coordinates) || location.coordinates.length < 2) {
      return null;
    }
    const [longitude, latitude] = location.coordinates;
    return { latitude, longitude };
  }

  private verifyHospitalAuthorization(hospitalIdStr: string, incident: any, userRole: string): void {
    if (userRole === 'admin') {
      return;
    }

    const acceptedByHospId = incident.accepted_by?.hospital_id?.toString();
    if (acceptedByHospId && acceptedByHospId === hospitalIdStr) {
      return; // Hospital is the assigned responder
    }

    if (acceptedByHospId && acceptedByHospId !== hospitalIdStr) {
      throw new RoutingForbiddenError(
        'Incident is assigned to another medical facility. Access restricted.'
      );
    }

    const finalistHospIds = (incident.routing_data?.final_list || []).map((id: any) => id?.toString());
    if (finalistHospIds.includes(hospitalIdStr)) {
      return;
    }

    if (incident.status === 'PENDING' || incident.status === 'DISPATCHED' || incident.status === 'PENDING_TRIAGE') {
      return;
    }

    throw new RoutingForbiddenError('Hospital is not authorized for this incident');
  }

  private buildCacheKey(
    hospitalId: string,
    incidentId: string,
    dest: Coordinates,
    options?: RouteCalculationOptions
  ): string {
    const lat = dest.latitude.toFixed(5);
    const lng = dest.longitude.toFixed(5);
    const mode = options?.travelMode || 'DRIVE';
    const pref = options?.routingPreference || 'TRAFFIC_AWARE_OPTIMAL';
    return `route:${hospitalId}:${incidentId}:${lat},${lng}:${mode}:${pref}`;
  }

  private getFromCache(key: string): NormalizedRouteResult | null {
    const entry = this.cache.get(key);
    if (!entry) return null;
    if (Date.now() > entry.expiresAt) {
      this.cache.delete(key);
      return null;
    }
    return entry.data;
  }

  private saveToCache(key: string, data: NormalizedRouteResult): void {
    const ttlMs = (env.ROUTE_CACHE_TTL_SECONDS || 60) * 1000;
    this.cache.set(key, {
      data,
      expiresAt: Date.now() + ttlMs,
    });

    if (this.cache.size > 200) {
      const now = Date.now();
      for (const [k, v] of this.cache.entries()) {
        if (now > v.expiresAt) this.cache.delete(k);
      }
    }
  }

  public clearCache(): void {
    this.cache.clear();
  }

  private recordFailure(
    hospitalId: string,
    incidentId: string,
    errorMessage: string,
    startTime: number
  ): void {
    this.metrics.failureTotal++;
    this.logAuditEvent({
      incidentId: incidentId || 'UNKNOWN',
      hospitalId: hospitalId || 'UNKNOWN',
      provider: this.provider.name,
      status: 'FAILURE',
      latencyMs: Date.now() - startTime,
      timestamp: new Date().toISOString(),
      error: errorMessage,
    });
  }

  private logAuditEvent(record: RouteMetricRecord): void {
    logger.info(`[ROUTING_AUDIT] status=${record.status} provider=${record.provider} hospital=${record.hospitalId} incident=${record.incidentId} latency=${record.latencyMs}ms`, {
      event: `ROUTE_${record.status}`,
      incidentId: record.incidentId,
      hospitalId: record.hospitalId,
      latencyMs: record.latencyMs,
      timestamp: record.timestamp,
    });
  }

  public getMetrics() {
    const avgLatency =
      this.metrics.successTotal > 0
        ? Math.round(this.metrics.totalLatencyMs / this.metrics.successTotal)
        : 0;

    return {
      requestsTotal: this.metrics.requestsTotal,
      successTotal: this.metrics.successTotal,
      failureTotal: this.metrics.failureTotal,
      cacheHits: this.metrics.cacheHits,
      cacheMisses: this.metrics.cacheMisses,
      lastLatencyMs: this.metrics.lastLatencyMs,
      averageLatencyMs: avgLatency,
      provider: this.provider.name,
    };
  }
}

export const routingService = new RoutingService();
