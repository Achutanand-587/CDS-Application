import { Types } from 'mongoose';

export interface IPassenger {
  name: string;
  age: number;
  blood_group: string;
  emergency_contact: string;
  medical_conditions: string[];
}

export interface ITelemetry {
  speed_kmh: number;
  airbag_deployed: boolean;
}

export interface IRejection {
  hospital_id: Types.ObjectId;
  reason: string;
  timestamp: Date;
}

export interface IAcceptedBy {
  hospital_id: Types.ObjectId;
  timestamp: Date;
}

export interface IRoutingData {
  alpha_list: Types.ObjectId[];
  luna_list: Types.ObjectId[];
  final_list: Types.ObjectId[];
  ml_score?: number;
}

export type IncidentStatus = 'PENDING' | 'DISPATCHED' | 'ACCEPTED' | 'REJECTED' | 'RESOLVED' | 'ESCALATED';

export interface IIncident {
  _id: Types.ObjectId;
  incident_hash: string;
  device_id: string;
  timestamp: Date;
  location: {
    type: 'Point';
    coordinates: [number, number]; // [lng, lat]
  };
  telemetry: ITelemetry;
  passengers: IPassenger[];
  status: IncidentStatus;
  triage_severity?: string;
  routing_data: IRoutingData;
  rejections: IRejection[];
  accepted_by?: IAcceptedBy;
  current_dispatch_index: number;
  createdAt: Date;
  updatedAt: Date;
}
