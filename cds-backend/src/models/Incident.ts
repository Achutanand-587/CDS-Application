import mongoose, { Schema, Document } from 'mongoose';
import { IIncident } from '../interfaces';

const PassengerSchema = new Schema({
  name: { type: String, required: true },
  age: { type: Number },
  blood_group: { type: String },
  emergency_contact: { type: String },
  medical_conditions: [{ type: String }],
}, { _id: false });

const RejectionSchema = new Schema({
  hospital_id: { type: Schema.Types.ObjectId, ref: 'Hospital' },
  reason: { type: String },
  timestamp: { type: Date, default: Date.now },
}, { _id: false });

const IncidentSchema = new Schema({
  incident_hash: { type: String, unique: true, index: true, required: true },
  device_id: { type: String, required: true },
  timestamp: { type: Date, required: true, default: Date.now },
  location: {
    type: { type: String, enum: ['Point'], default: 'Point', required: true },
    coordinates: { type: [Number], required: true }, // [longitude, latitude]
  },
  telemetry: {
    speed_kmh: { type: Number },
    airbag_deployed: { type: Boolean },
  },
  passengers: [PassengerSchema],
  status: {
    type: String,
    enum: ['PENDING', 'DISPATCHED', 'ACCEPTED', 'REJECTED', 'RESOLVED', 'ESCALATED'],
    default: 'PENDING',
    required: true,
  },
  triage_severity: { type: String },
  routing_data: {
    alpha_list: [{ type: Schema.Types.ObjectId, ref: 'Hospital' }],
    luna_list: [{ type: Schema.Types.ObjectId, ref: 'Hospital' }],
    final_list: [{ type: Schema.Types.ObjectId, ref: 'Hospital' }],
    ml_score: { type: Number },
  },
  rejections: [RejectionSchema],
  accepted_by: {
    hospital_id: { type: Schema.Types.ObjectId, ref: 'Hospital' },
    timestamp: { type: Date },
  },
  current_dispatch_index: { type: Number, default: 0 },
}, { timestamps: true });

IncidentSchema.index({ location: '2dsphere' });
IncidentSchema.index({ status: 1, 'accepted_by.hospital_id': 1 });

export const Incident = mongoose.model<IIncident & Document>('Incident', IncidentSchema);
