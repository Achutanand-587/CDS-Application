import mongoose, { Schema, Document } from 'mongoose';
import { IAuthUser } from '../interfaces';

const AuthUserSchema = new Schema({
  email: { type: String, unique: true, required: true, lowercase: true, trim: true },
  password_hash: { type: String, required: true },
  role: { type: String, enum: ['hospital', 'police', 'admin'], required: true },
  entity_id: { type: String },
  active: { type: Boolean, default: true },
}, { timestamps: true });

export const AuthUser = mongoose.model<IAuthUser & Document>('AuthUser', AuthUserSchema);
