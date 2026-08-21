import axios from 'axios';
import { env } from '../config/env';
import { haversineDistance } from '../utils/geo';
import { logger } from '../utils/logger';
import { IRoutingStrategy, IIncident, IHospital, RankedHospital } from '../interfaces';

export class StaticDistanceStrategy implements IRoutingStrategy {
  name = 'alpha_static_distance';

  async rank(incident: IIncident, candidateHospitals: IHospital[]): Promise<RankedHospital[]> {
    if (!candidateHospitals.length) return [];

    try {
      const origins = `${incident.location.coordinates[0]},${incident.location.coordinates[1]}`;
      const destinations = candidateHospitals
        .map(h => `${h.location.coordinates[0]},${h.location.coordinates[1]}`)
        .join(';');

      const url = `${env.OSRM_URL}/table/v1/driving/${origins};${destinations}?sources=0`;
      const response = await axios.get(url);

      if (response.data && response.data.code === 'Ok' && response.data.distances) {
        const distances = response.data.distances[0];
        const ranked = candidateHospitals.map((hospital, index) => ({
          hospital_id: hospital._id,
          hospital,
          score: distances[index], // lower distance = lower score
          metadata: { strategy: this.name, distance_meters: distances[index] }
        }));
        
        return ranked.sort((a, b) => a.score - b.score);
      }
    } catch (error) {
      logger.warn('OSRM API failed in StaticDistanceStrategy, falling back to haversine distance', { error });
    }

    // Fallback to haversine
    const ranked = candidateHospitals.map(hospital => {
      const distance = haversineDistance(
        incident.location.coordinates[1], incident.location.coordinates[0],
        hospital.location.coordinates[1], hospital.location.coordinates[0]
      );
      return {
        hospital_id: hospital._id,
        hospital,
        score: distance,
        metadata: { strategy: this.name, distance_meters: distance, fallback: true }
      };
    });

    return ranked.sort((a, b) => a.score - b.score);
  }
}
