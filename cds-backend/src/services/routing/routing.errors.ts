export type RoutingErrorCode =
  | 'ROUTE_PROVIDER_UNAVAILABLE'
  | 'ROUTE_NOT_FOUND'
  | 'INVALID_COORDINATES'
  | 'HOSPITAL_LOCATION_MISSING'
  | 'ACCIDENT_LOCATION_MISSING'
  | 'RATE_LIMITED'
  | 'UNAUTHORIZED'
  | 'FORBIDDEN'
  | 'TIMEOUT'
  | 'UNKNOWN_PROVIDER_ERROR';

export class RoutingError extends Error {
  public readonly code: RoutingErrorCode;
  public readonly statusCode: number;
  public readonly isTransient: boolean;

  constructor(message: string, code: RoutingErrorCode, statusCode = 500, isTransient = false) {
    super(message);
    this.name = 'RoutingError';
    this.code = code;
    this.statusCode = statusCode;
    this.isTransient = isTransient;
    Object.setPrototypeOf(this, new.target.prototype);
  }
}

export class RouteProviderUnavailableError extends RoutingError {
  constructor(message = 'Routing service is temporarily unavailable') {
    super(message, 'ROUTE_PROVIDER_UNAVAILABLE', 503, true);
  }
}

export class RouteNotFoundError extends RoutingError {
  constructor(message = 'No drivable road route found between origin and destination') {
    super(message, 'ROUTE_NOT_FOUND', 404, false);
  }
}

export class InvalidCoordinatesError extends RoutingError {
  constructor(message = 'Invalid geographic coordinates supplied') {
    super(message, 'INVALID_COORDINATES', 400, false);
  }
}

export class HospitalLocationMissingError extends RoutingError {
  constructor(message = 'Hospital record has no valid geographic location configured') {
    super(message, 'HOSPITAL_LOCATION_MISSING', 404, false);
  }
}

export class AccidentLocationMissingError extends RoutingError {
  constructor(message = 'Emergency incident does not have verified accident coordinates') {
    super(message, 'ACCIDENT_LOCATION_MISSING', 400, false);
  }
}

export class RoutingRateLimitedError extends RoutingError {
  constructor(message = 'Routing provider rate limit exceeded') {
    super(message, 'RATE_LIMITED', 429, true);
  }
}

export class RoutingUnauthorizedError extends RoutingError {
  constructor(message = 'Authentication required for emergency route access') {
    super(message, 'UNAUTHORIZED', 401, false);
  }
}

export class RoutingForbiddenError extends RoutingError {
  constructor(message = 'Access denied: Hospital is not authorized for this emergency incident') {
    super(message, 'FORBIDDEN', 403, false);
  }
}

export class RoutingTimeoutError extends RoutingError {
  constructor(message = 'Route calculation timed out while contacting provider') {
    super(message, 'TIMEOUT', 504, true);
  }
}

export class UnknownProviderError extends RoutingError {
  constructor(message = 'An unexpected error occurred in the routing provider') {
    super(message, 'UNKNOWN_PROVIDER_ERROR', 502, false);
  }
}
