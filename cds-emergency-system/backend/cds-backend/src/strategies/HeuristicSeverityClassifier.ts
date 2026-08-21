import { ISeverityClassifier, IIncident, SeverityResult } from '../interfaces';

export class HeuristicSeverityClassifier implements ISeverityClassifier {
  name = 'heuristic_severity_classifier';

  async classify(incident: IIncident): Promise<SeverityResult> {
    const speed = incident.telemetry?.speed_kmh || 0;
    const airbagDeployed = incident.telemetry?.airbag_deployed || false;

    if (airbagDeployed && speed > 80) {
      return { severity: 'CRITICAL', score: 1.0, metadata: { source: 'telemetry_heuristic' } };
    } else if (airbagDeployed || speed > 50) {
      return { severity: 'SEVERE', score: 0.75, metadata: { source: 'telemetry_heuristic' } };
    } else if (speed > 25) {
      return { severity: 'MODERATE', score: 0.5, metadata: { source: 'telemetry_heuristic' } };
    }

    return { severity: 'LOW', score: 0.25, metadata: { source: 'telemetry_heuristic' } };
  }
}
