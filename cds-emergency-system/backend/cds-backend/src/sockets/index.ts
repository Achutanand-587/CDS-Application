import { Server } from 'socket.io';
import { setupHospitalNamespace } from './hospitalNamespace';
import { setupPoliceNamespace } from './policeNamespace';
import { setupAdminNamespace } from './adminNamespace';

export const setupSocketNamespaces = (io: Server) => {
  setupHospitalNamespace(io);
  setupPoliceNamespace(io);
  setupAdminNamespace(io);
};
