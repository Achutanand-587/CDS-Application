const mongoose = require('mongoose');

const ProfileSchema = new mongoose.Schema({
  profile_id: { type: String, required: true },
  name: { type: String, required: true },
  age: { type: Number, required: true },
  blood_group: { type: String, required: true },
  emergency_contact: { type: String, required: true },
  medical_flags: {
    allergies: String,
    conditions: String
  }
}, { _id: false });

const IncidentSchema = new mongoose.Schema({
  incident_hash: { type: String, required: true, unique: true },
  timestamp: { type: Date, default: Date.now },
  coordinates: {
    type: { type: String, default: 'Point' },
    coordinates: [Number] // [longitude, latitude]
  },
  network_mode_used: { type: String, required: true }
}, { _id: false });

const UserSchema = new mongoose.Schema({
  user_id: { type: String, required: true, unique: true },
  auth_provider: { type: String, required: true },
  mobile: { type: String },
  vehicle_details: {
    reg_number: { type: String, required: true },
    model: { type: String, required: true }
  },
  profiles_bank: [ProfileSchema],
  active_trip: {
    trip_id: String,
    synced_at: Date,
    passenger_ids: [String]
  },
  incident_history: [IncidentSchema]
});

// Indices for Analytics
UserSchema.index({ "incident_history.coordinates": "2dsphere" });
UserSchema.index({ "incident_history.network_mode_used": 1 });

module.exports = mongoose.model('User', UserSchema);
