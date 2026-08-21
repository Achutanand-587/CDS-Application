import { Types } from 'mongoose';

export type AuthRole = 'hospital' | 'police' | 'admin';

export interface IAuthUser {
  _id: Types.ObjectId;
  email: string;
  password_hash: string;
  role: AuthRole;
  entity_id: string; // links to hospital_id or police_station_id
  active: boolean;
  createdAt: Date;
  updatedAt: Date;
}
