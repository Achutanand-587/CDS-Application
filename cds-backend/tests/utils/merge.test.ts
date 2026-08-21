import { weightedRankMerge, rankedToIds } from '../../src/utils/merge';
import { Types } from 'mongoose';
import { RankedHospital } from '../../src/interfaces';

function makeRankedHospital(name: string, score: number): RankedHospital {
  const id = new Types.ObjectId();
  return {
    hospital_id: id,
    hospital: {
      _id: id,
      name,
      location: { type: 'Point' as const, coordinates: [78.4867, 17.385] as [number, number] },
      capacity: { icu_beds: 10, general_beds: 50 },
      contact: '+91-40-12345678',
      active: true,
      createdAt: new Date(),
      updatedAt: new Date(),
    },
    score,
  };
}

describe('Weighted Rank Merge', () => {
  it('should merge two lists with equal weights', () => {
    const h1 = makeRankedHospital('Hospital A', 100);
    const h2 = makeRankedHospital('Hospital B', 200);
    const h3 = makeRankedHospital('Hospital C', 300);

    const result = weightedRankMerge([
      { weight: 0.5, hospitals: [h1, h2, h3] }, // A=0, B=1, C=2
      { weight: 0.5, hospitals: [h3, h1, h2] }, // C=0, A=1, B=2
    ]);

    expect(result.length).toBe(3);
    // A: 0*0.5 + 1*0.5 = 0.5
    // B: 1*0.5 + 2*0.5 = 1.5
    // C: 2*0.5 + 0*0.5 = 1.0
    // Order: A, C, B
    expect(result[0].hospital.name).toBe('Hospital A');
    expect(result[1].hospital.name).toBe('Hospital C');
    expect(result[2].hospital.name).toBe('Hospital B');
  });

  it('should handle empty lists', () => {
    const result = weightedRankMerge([]);
    expect(result).toEqual([]);
  });

  it('should skip lists with zero weight', () => {
    const h1 = makeRankedHospital('Hospital A', 100);
    const h2 = makeRankedHospital('Hospital B', 200);

    const result = weightedRankMerge([
      { weight: 1.0, hospitals: [h1, h2] },
      { weight: 0, hospitals: [h2, h1] },
    ]);

    expect(result[0].hospital.name).toBe('Hospital A');
    expect(result[1].hospital.name).toBe('Hospital B');
  });

  it('should handle single list', () => {
    const h1 = makeRankedHospital('Hospital A', 100);
    const h2 = makeRankedHospital('Hospital B', 200);

    const result = weightedRankMerge([
      { weight: 1.0, hospitals: [h1, h2] },
    ]);

    expect(result.length).toBe(2);
    expect(result[0].hospital.name).toBe('Hospital A');
  });
});

describe('rankedToIds', () => {
  it('should extract hospital IDs in order', () => {
    const h1 = makeRankedHospital('A', 1);
    const h2 = makeRankedHospital('B', 2);

    const ids = rankedToIds([h1, h2]);
    expect(ids.length).toBe(2);
    expect(ids[0]).toEqual(h1.hospital_id);
    expect(ids[1]).toEqual(h2.hospital_id);
  });
});
