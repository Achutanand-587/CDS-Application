import { IIncident } from './IIncident';

/**
 * Severity classification result from an ML model or heuristic.
 */
export interface SeverityResult {
  severity: string;    // e.g. 'CRITICAL', 'SEVERE', 'MODERATE', 'MINOR'
  score: number;       // 0.0 to 1.0 confidence / severity score
  metadata?: Record<string, unknown>;
}

/**
 * Pluggable severity classifier interface.
 * Allows ML models to be swapped in for triage classification.
 */
export interface ISeverityClassifier {
  name: string;
  classify(incident: IIncident): Promise<SeverityResult>;
}
