export interface Coordinates {
  latitude: number;
  longitude: number;
}

export type TrafficCondition = 'NORMAL' | 'MODERATE' | 'HEAVY' | 'SEVERE';

export type TravelMode = 'DRIVE' | 'TWO_WHEELER' | 'WALK';
export type RoutingPreference = 'TRAFFIC_AWARE_OPTIMAL' | 'TRAFFIC_AWARE' | 'TRAFFIC_UNAWARE';

export interface RouteCalculationOptions {
  travelMode?: TravelMode;
  routingPreference?: RoutingPreference;
  departureTime?: string | Date;
  languageCode?: string;
}

export interface NormalizedRouteResult {
  origin: Coordinates;
  destination: Coordinates;
  distanceMeters: number;
  durationSeconds: number;
  trafficAware: boolean;
  trafficCondition: TrafficCondition;
  polyline: string;
  decodedCoordinates: [number, number][]; // [lat, lng] points for rendering
  summary: string;
  warnings: string[];
  calculatedAt: string;
}

export interface RouteResponseDTO {
  incidentId: string;
  incidentHash?: string;
  hospitalId: string;
  hospitalName: string;
  origin: Coordinates;
  destination: Coordinates;
  route: NormalizedRouteResult;
  calculatedAt: string;
  cached: boolean;
}

export interface RouteMetricRecord {
  incidentId: string;
  hospitalId: string;
  provider: string;
  status: 'SUCCESS' | 'FAILURE' | 'CACHE_HIT';
  latencyMs: number;
  timestamp: string;
  error?: string;
}
