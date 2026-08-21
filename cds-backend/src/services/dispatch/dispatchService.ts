import mongoose from 'mongoose';
import { logger } from '../../utils/logger';
import { notificationService } from '../notifications/notificationService';
import { findNearby } from '../../utils/geo';
import { Incident } from '../../models/Incident';
import { PoliceStation } from '../../models/PoliceStation';

export const dispatchService = {
  async startDispatch(incidentId: string) {
    await Incident.findByIdAndUpdate(incidentId, {
      status: 'DISPATCHED',
      current_dispatch_index: 0,
    });

    await this.dispatchToHospital(incidentId, 0);
  },

  async dispatchToHospital(incidentId: string, hospitalIndex: number) {
    const incident = await Incident.findById(incidentId);
    if (!incident) return;

    const finalList = incident.routing_data?.final_list || [];

    if (hospitalIndex >= finalList.length) {
      await Incident.findByIdAndUpdate(incidentId, { status: 'ESCALATED' });
      notificationService.emitIncidentEscalated(incident.toObject());
      return;
    }

    const targetHospitalId = finalList[hospitalIndex];

    await Incident.findByIdAndUpdate(incidentId, {
      current_dispatch_index: hospitalIndex,
    });

    notificationService.emitIncidentOffer(targetHospitalId.toString(), incident.toObject());
  },

  async handleHospitalResponse(incidentId: string, hospitalId: string, accepted: boolean, reason?: string) {
    const incident = await Incident.findById(incidentId);
    if (!incident) throw new Error('Incident not found');
    if (incident.status !== 'DISPATCHED') throw new Error('Incident is not in DISPATCHED state');

    if (accepted) {
      // Find nearest police station
      const [lng, lat] = incident.location.coordinates;
      const stations = await findNearby(
        PoliceStation,
        lng,
        lat,
        50000,
        1
      );
      const nearestPolice = stations.length > 0 ? stations[0] : null;

      await Incident.findByIdAndUpdate(incidentId, {
        status: 'ACCEPTED',
        accepted_by: {
          hospital_id: new mongoose.Types.ObjectId(hospitalId),
          timestamp: new Date(),
        },
      });

      if (nearestPolice) {
        notificationService.emitIncidentAccepted((nearestPolice as any)._id.toString(), {
          incidentId,
          location: incident.location,
          hospital: hospitalId,
          policeStation: (nearestPolice as any)._id.toString(),
        });
      }

      return { status: 'ACCEPTED' };
    } else {
      // Rejected
      await Incident.findByIdAndUpdate(incidentId, {
        $push: {
          rejections: {
            hospital_id: new mongoose.Types.ObjectId(hospitalId),
            reason: reason || 'No reason provided',
            timestamp: new Date(),
          },
        },
        $inc: { current_dispatch_index: 1 },
      });

      const nextIndex = (incident.current_dispatch_index || 0) + 1;
      await this.dispatchToHospital(incidentId, nextIndex);

      return { status: 'DISPATCHED' };
    }
  },

  async handleDispatchTimeout(incidentId: string) {
    const incident = await Incident.findById(incidentId);
    if (!incident) return;

    if (incident.status === 'DISPATCHED') {
      const currentIndex = incident.current_dispatch_index || 0;
      const finalList = incident.routing_data?.final_list || [];
      const currentHospitalId = finalList[currentIndex];

      if (currentHospitalId) {
        await this.handleHospitalResponse(incidentId, currentHospitalId.toString(), false, 'TIMEOUT');
      }
    }
  },
};
