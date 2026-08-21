import mongoose, { Schema, Document } from 'mongoose';
import { IUser } from '../interfaces';

const VehicleSchema = new Schema({
  vin: { type: String },
  license_plate: { type: String },
  model: { type: String },
}, { _id: false });

const UserSchema = new Schema({
  user_id: { type: String, unique: true, required: true },
  primary_profile: {
    name: { type: String },
    mobile: { type: String },
    blood_group: { type: String },
    emergency_contacts: [{ type: String }],
  },
  registered_vehicles: [VehicleSchema],
}, { timestamps: true });

export const User = mongoose.model<IUser & Document>('User', UserSchema);
