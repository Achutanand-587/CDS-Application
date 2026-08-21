# Standalone Real-Time Operations Backend (ops-backend)

This Node.js / Express / Socket.io server powers the real-time operational dashboard views and simulates database isolation architecture.

## Features
- **Socket.io Streaming**: Multi-client event synchronization (`INIT_STATE`, `NEW_CRASH_ALERT`, `INCIDENT_ACCEPTED_SYNC`, `INCIDENT_REJECTED_CASCADE_SYNC`)
- **Database Isolation Simulation**: Strictly isolates `users_app_db` (sensitive profile records) from `emergency_operations_db` (operational incident records)
- **REST Endpoints**:
  - `GET /api/health`: Health status & database isolation status
  - `GET /api/ops/incidents`: Fetch active incident feeds
  - `POST /api/ops/trigger-crash`: Manually trigger a crash signal

## Run Server
```bash
npm install
node server.js
```
Listens on `http://localhost:3000`.
