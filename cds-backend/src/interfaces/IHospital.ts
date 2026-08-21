import { Types } from 'mongoose';

export interface IHospitalCapacity {
  icu_beds: number;
  general_beds: number;
}

export interface IHospital {
  _id: Types.ObjectId;
  name: string;
  location: {
    type: 'Point';
    coordinates: [number, number]; // [lng, lat]
  };
  capacity: IHospitalCapacity;
  contact: string;
  active: boolean;
  createdAt: Date;
  updatedAt: Date;
}
