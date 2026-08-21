import { Types } from 'mongoose';
import { IIncident } from './IIncident';
import { IHospital } from './IHospital';

/**
 * A hospital with its computed ranking score from a routing strategy.
 */
export interface RankedHospital {
  hospital_id: Types.ObjectId;
  hospital: IHospital;
  score: number;       // lower is better (distance in meters or ETA in seconds)
  metadata?: Record<string, unknown>; // strategy-specific data (distance, duration, etc.)
}

/**
 * Pluggable routing strategy interface.
 * All routing engines (Alpha/Luna/ML) implement this so they can be
 * swapped, combined, or extended without touching the dispatch layer.
 */
export interface IRoutingStrategy {
  name: string;
  rank(incident: IIncident, candidateHospitals: IHospital[]): Promise<RankedHospital[]>;
}
