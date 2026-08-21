import { Types } from 'mongoose';

export interface IPoliceStation {
  _id: Types.ObjectId;
  name: string;
  location: {
    type: 'Point';
    coordinates: [number, number]; // [lng, lat]
  };
  jurisdiction: string;
  contact: string;
  createdAt: Date;
  updatedAt: Date;
}
