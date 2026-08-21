import { getIO } from '../../config/socket';

export const notificationService = {
  notifyHospital(hospitalId: string, event: string, data: any) {
    const io = getIO();
    io.of('/hospital').to(hospitalId).emit(event, data);
  },

  notifyPolice(stationId: string, event: string, data: any) {
    const io = getIO();
    io.of('/police').to(stationId).emit(event, data);
  },

  notifyAdmin(event: string, data: any) {
    const io = getIO();
    io.of('/admin').emit(event, data);
  },

  emitIncidentOffer(hospitalId: string, incident: any) {
    const summary = {
      _id: incident._id,
      location: incident.location,
      triage_severity: incident.triage_severity,
      timestamp: incident.timestamp || incident.created_at
    };
    this.notifyHospital(hospitalId, 'incident:offer', summary);
  },

  emitIncidentAccepted(stationId: string, data: { incidentId?: string; location: any; hospital: string; policeStation: string }) {
    this.notifyPolice(stationId, 'incident:accepted', data);
  },

  emitIncidentEscalated(incident: any) {
    const summary = {
      _id: incident._id,
      location: incident.location,
      triage_severity: incident.triage_severity,
      status: incident.status,
      routing_data: incident.routing_data
    };
    this.notifyAdmin('incident:escalate', summary);
  }
};
