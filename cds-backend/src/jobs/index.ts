import { startDispatchTimeoutJob, stopDispatchTimeoutJob } from './dispatchTimeoutJob';
import { startStaleIncidentCleanupJob, stopStaleIncidentCleanupJob } from './staleIncidentCleanup';

export const startAllJobs = () => {
  startDispatchTimeoutJob();
  startStaleIncidentCleanupJob();
};

export const stopAllJobs = () => {
  stopDispatchTimeoutJob();
  stopStaleIncidentCleanupJob();
};
