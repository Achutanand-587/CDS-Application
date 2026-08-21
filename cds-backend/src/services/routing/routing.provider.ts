import { Coordinates, NormalizedRouteResult, RouteCalculationOptions } from './routing.types';

export interface IRoutingProvider {
  readonly name: string;
  calculateRoute(
    origin: Coordinates,
    destination: Coordinates,
    options?: RouteCalculationOptions
  ): Promise<NormalizedRouteResult>;
}
