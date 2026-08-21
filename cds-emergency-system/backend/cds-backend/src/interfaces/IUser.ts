import { Types } from 'mongoose';

export interface IRegisteredVehicle {
  vin: string;
  license_plate: string;
  model: string;
}

export interface IPrimaryProfile {
  name: string;
  mobile: string;
  blood_group: string;
  emergency_contacts: string[];
}

export interface IUser {
  _id: Types.ObjectId;
  user_id: string;
  primary_profile: IPrimaryProfile;
  registered_vehicles: IRegisteredVehicle[];
  createdAt: Date;
  updatedAt: Date;
}
