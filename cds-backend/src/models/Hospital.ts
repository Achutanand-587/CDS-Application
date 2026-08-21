import mongoose, { Schema, Document } from 'mongoose';
import { IHospital } from '../interfaces';

const HospitalSchema = new Schema({
  name: { type: String, required: true },
  location: {
    type: { type: String, enum: ['Point'], default: 'Point', required: true },
    coordinates: { type: [Number], required: true },
  },
  capacity: {
    icu_beds: { type: Number, default: 0 },
    general_beds: { type: Number, default: 0 },
  },
  contact: { type: String },
  active: { type: Boolean, default: true },
}, { timestamps: true });

HospitalSchema.index({ location: '2dsphere' });

export const Hospital = mongoose.model<IHospital & Document>('Hospital', HospitalSchema);
