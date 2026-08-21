import mongoose, { Schema, Document } from 'mongoose';
import { IPoliceStation } from '../interfaces';

const PoliceStationSchema = new Schema({
  name: { type: String, required: true },
  location: {
    type: { type: String, enum: ['Point'], default: 'Point', required: true },
    coordinates: { type: [Number], required: true },
  },
  jurisdiction: { type: String },
  contact: { type: String },
}, { timestamps: true });

PoliceStationSchema.index({ location: '2dsphere' });

export const PoliceStation = mongoose.model<IPoliceStation & Document>('PoliceStation', PoliceStationSchema);
