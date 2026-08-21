import { Model } from 'mongoose';

/**
 * Find the nearest documents to a given point using MongoDB 2dsphere index.
 * Returns documents sorted by proximity.
 */
export async function findNearby<T>(
  model: Model<T>,
  lng: number,
  lat: number,
  maxDistanceMeters: number,
  limit: number,
  additionalFilter: Record<string, unknown> = {},
): Promise<T[]> {
  return model
    .find({
      ...additionalFilter,
      location: {
        $near: {
          $geometry: { type: 'Point', coordinates: [lng, lat] },
          $maxDistance: maxDistanceMeters,
        },
      },
    })
    .limit(limit)
    .lean<T[]>()
    .exec();
}

/**
 * Calculate Haversine distance between two points (fast fallback when OSRM is unavailable).
 * Returns distance in meters.
 */
export function haversineDistance(
  lat1: number, lng1: number,
  lat2: number, lng2: number,
): number {
  const R = 6371000; // Earth radius in meters
  const dLat = toRad(lat2 - lat1);
  const dLng = toRad(lng2 - lng1);
  const a =
    Math.sin(dLat / 2) ** 2 +
    Math.cos(toRad(lat1)) * Math.cos(toRad(lat2)) * Math.sin(dLng / 2) ** 2;
  return R * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
}

function toRad(deg: number): number {
  return (deg * Math.PI) / 180;
}
