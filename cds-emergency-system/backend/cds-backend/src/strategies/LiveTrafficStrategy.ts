import axios from 'axios';
import { env } from '../config/env';
import { haversineDistance } from '../utils/geo';
import { logger } from '../utils/logger';
import { IRoutingStrategy, IIncident, IHospital, RankedHospital } from '../interfaces';

export class LiveTrafficStrategy implements IRoutingStrategy {
  name = 'luna_live_traffic';

  async rank(incident: IIncident, candidateHospitals: IHospital[]): Promise<RankedHospital[]> {
    if (!candidateHospitals.length) return [];

    if (env.GOOGLE_MAPS_API_KEY) {
      try {
        const origins = `${incident.location.coordinates[1]},${incident.location.coordinates[0]}`; // lat,lng
        const destinations = candidateHospitals
          .map(h => `${h.location.coordinates[1]},${h.location.coordinates[0]}`)
          .join('|');

        const url = `https://maps.googleapis.com/maps/api/distancematrix/json?origins=${origins}&destinations=${destinations}&key=${env.GOOGLE_MAPS_API_KEY}&departure_time=now`;
        const response = await axios.get(url);

        if (response.data && response.data.status === 'OK') {
          const elements = response.data.rows[0].elements;
          const ranked: RankedHospital[] = [];

          for (let i = 0; i < candidateHospitals.length; i++) {
            const element = elements[i];
            let duration = Infinity;
            if (element.status === 'OK') {
              duration = element.duration_in_traffic ? element.duration_in_traffic.value : element.duration.value;
            }
            ranked.push({
              hospital_id: candidateHospitals[i]._id,
              hospital: candidateHospitals[i],
              score: duration, // lower duration = lower score
              metadata: { strategy: this.name, duration_seconds: duration }
            });
          }
          
          return ranked.sort((a, b) => a.score - b.score);
        }
      } catch (error) {
        logger.warn('Google Maps API failed in LiveTrafficStrategy, falling back to haversine', { error });
      }
    } else {
      logger.warn('GOOGLE_MAPS_API_KEY missing, using haversine fallback in LiveTrafficStrategy');
    }

    // Fallback: haversine / 40 km/h
    const SPEED_KMH = 40;
    const SPEED_MS = (SPEED_KMH * 1000) / 3600;

    const ranked = candidateHospitals.map(hospital => {
      const distance = haversineDistance(
        incident.location.coordinates[1], incident.location.coordinates[0],
        hospital.location.coordinates[1], hospital.location.coordinates[0]
      );
      const estimatedTime = distance / SPEED_MS; // score in seconds
      return {
        hospital_id: hospital._id,
        hospital,
        score: estimatedTime,
        metadata: { strategy: this.name, duration_seconds: estimatedTime, fallback: true }
      };
    });

    return ranked.sort((a, b) => a.score - b.score);
  }
}
