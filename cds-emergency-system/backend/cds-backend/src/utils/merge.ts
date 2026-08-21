import { RankedHospital } from '../interfaces';
import { Types } from 'mongoose';

/**
 * Weighted rank merge: combines ranked hospital lists from multiple strategies.
 *
 * Uses Borda-count-style scoring — each hospital gets points based on its
 * position in each strategy's list (lower position = fewer penalty points).
 * The final score is a weighted sum across all strategies.
 *
 * Lower final score = higher priority.
 */
export function weightedRankMerge(
  rankedLists: { weight: number; hospitals: RankedHospital[] }[],
): RankedHospital[] {
  // Accumulate weighted position scores per hospital
  const scoreMap = new Map<string, { totalScore: number; hospital: RankedHospital }>();

  for (const { weight, hospitals } of rankedLists) {
    if (weight <= 0 || hospitals.length === 0) continue;

    for (let i = 0; i < hospitals.length; i++) {
      const h = hospitals[i];
      const id = h.hospital_id.toString();
      const positionScore = i * weight; // lower index = better

      const existing = scoreMap.get(id);
      if (existing) {
        existing.totalScore += positionScore;
      } else {
        scoreMap.set(id, { totalScore: positionScore, hospital: h });
      }
    }
  }

  // Sort by accumulated score (ascending — lower is better)
  const merged = Array.from(scoreMap.values())
    .sort((a, b) => a.totalScore - b.totalScore)
    .map((entry) => ({
      ...entry.hospital,
      score: entry.totalScore,
    }));

  return merged;
}

/**
 * Extract just the hospital IDs from a ranked list.
 */
export function rankedToIds(ranked: RankedHospital[]): Types.ObjectId[] {
  return ranked.map((r) => r.hospital_id);
}
