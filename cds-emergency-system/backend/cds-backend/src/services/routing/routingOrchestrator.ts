import { env } from '../../config/env';
import { logger } from '../../utils/logger';
import mongoose from 'mongoose';
import { IRoutingStrategy, ISeverityClassifier, RankedHospital } from '../../interfaces';
import { findNearby } from '../../utils/geo';
import { weightedRankMerge, rankedToIds } from '../../utils/merge';
import { dispatchService } from '../dispatch/dispatchService';

import { StaticDistanceStrategy } from '../../strategies/StaticDistanceStrategy';
import { LiveTrafficStrategy } from '../../strategies/LiveTrafficStrategy';
import { HeuristicSeverityClassifier } from '../../strategies/HeuristicSeverityClassifier';
import { Incident } from '../../models/Incident';
import { Hospital } from '../../models/Hospital';

class RoutingOrchestrator {
  private strategies: IRoutingStrategy[] = [];
  private severityClassifier: ISeverityClassifier;

  constructor() {
    this.severityClassifier = new HeuristicSeverityClassifier();

    this.registerStrategy(new StaticDistanceStrategy());
    this.registerStrategy(new LiveTrafficStrategy());
  }

  registerStrategy(strategy: IRoutingStrategy) {
    this.strategies.push(strategy);
  }

  getStrategies(): IRoutingStrategy[] {
    return this.strategies;
  }

  async processIncident(incidentId: string) {
    const incident = await Incident.findById(incidentId);
    if (!incident) {
      logger.error('Incident not found for routing', { incidentId });
      return;
    }

    const [lng, lat] = incident.location.coordinates;
    const radius = env.CANDIDATE_HOSPITAL_RADIUS_M;
    const limit = env.CANDIDATE_HOSPITAL_LIMIT;

    const candidateHospitals = await findNearby(
      Hospital,
      lng,
      lat,
      radius,
      limit,
      { active: true }
    );

    if (candidateHospitals.length === 0) {
      logger.warn('No candidate hospitals found', { incidentId });
      await Incident.findByIdAndUpdate(incidentId, { status: 'ESCALATED' });
      return;
    }

    // Run all strategies concurrently
    const results = await Promise.allSettled(
      this.strategies.map(strategy => strategy.rank(incident.toObject() as any, candidateHospitals as any[]))
    );

    // Collect results by strategy name
    const strategyResultMap: Record<string, RankedHospital[]> = {};
    results.forEach((res, index) => {
      const strategyName = this.strategies[index].name;
      if (res.status === 'fulfilled') {
        strategyResultMap[strategyName] = res.value;
      } else {
        logger.warn(`Strategy ${strategyName} failed`, { error: String(res.reason) });
        strategyResultMap[strategyName] = [];
      }
    });

    // Build weighted merge input (Alpha static distance + Luna live traffic)
    const rankedLists = [
      { weight: env.ROUTING_ALPHA_WEIGHT, hospitals: strategyResultMap['alpha_static_distance'] || [] },
      { weight: env.ROUTING_LUNA_WEIGHT, hospitals: strategyResultMap['luna_live_traffic'] || [] },
    ];

    const finalList = weightedRankMerge(rankedLists);

    // Run heuristic severity classifier
    let triageSeverity: string | undefined;
    let severityScore: number | undefined;
    try {
      const severityResult = await this.severityClassifier.classify(incident.toObject() as any);
      triageSeverity = severityResult.severity;
      severityScore = severityResult.score;
    } catch (error) {
      logger.error('Severity classification failed', { error: String(error) });
    }

    // Update incident with routing data
    await Incident.findByIdAndUpdate(incidentId, {
      routing_data: {
        alpha_list: rankedToIds(strategyResultMap['alpha_static_distance'] || []),
        luna_list: rankedToIds(strategyResultMap['luna_live_traffic'] || []),
        final_list: rankedToIds(finalList),
        ml_score: severityScore,
      },
      triage_severity: triageSeverity,
    });

    // Trigger dispatch cascade
    await dispatchService.startDispatch(incidentId);
  }
}

export const routingOrchestrator = new RoutingOrchestrator();
