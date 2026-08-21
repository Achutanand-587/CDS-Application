# CDS Backend — Crash Detection System

> Multi-network emergency response, real-time routing, and dynamic triage platform.

## Architecture

```
Edge Device → [HMAC] → Ingestion → Dedup (Redis) → Routing Orchestrator
                                                          ├── Alpha (OSRM distance)
                                                          └── Luna  (Google Maps ETA)
                                                                ↓
                                                    Weighted Merge → final_list
                                                                ↓
                                                    Dispatch Cascade (state machine)
                                                          ├── Hospital #1 → accept/reject/timeout
                                                          ├── Hospital #2 → ...
                                                          └── Escalate → Admin
                                                                ↓
                                                    Socket.io Real-Time Push
                                                          ├── /hospital namespace
                                                          ├── /police namespace
                                                          └── /admin namespace
```

## Quick Start

### Prerequisites
- Node.js 20+
- MongoDB 7+ (running locally or via Atlas)
- Redis 7+ (running locally)

### 1. Install dependencies
```bash
cd cds-backend
npm install
```

### 2. Configure environment
```bash
cp .env.example .env
# Edit .env — at minimum set JWT_SECRET and HMAC_SECRET
```

### 3. Seed sample data
```bash
npm run seed
```
Seeds 10 hospitals and 8 police stations around **Hyderabad, India (17.385°N, 78.4867°E)** plus demo auth users.

**Demo credentials:**
| Email | Password | Role |
|---|---|---|
| admin@cds.local | admin123 | admin |
| apollo@cds.local | hospital123 | hospital |
| nims@cds.local | hospital123 | hospital |
| police.bh@cds.local | police123 | police |

### 4. Run in development mode
```bash
npm run dev
```
Server starts on `http://localhost:4000`.

### 5. Run with Docker
```bash
docker-compose up --build
```
Brings up `app` (port 4000), `mongo` (27017), `redis` (6379).

---

## Environment Variables

| Variable | Default | Description |
|---|---|---|
| `PORT` | 4000 | Server port |
| `MONGODB_URI` | mongodb://127.0.0.1:27017/cds_backend | MongoDB connection string |
| `REDIS_URL` | redis://127.0.0.1:6379 | Redis connection string |
| `JWT_SECRET` | *(required)* | JWT signing secret |
| `JWT_EXPIRES_IN` | 24h | JWT token expiration |
| `HMAC_SECRET` | *(required)* | HMAC-SHA256 secret for edge device auth |
| `OSRM_URL` | http://127.0.0.1:5000 | OSRM routing engine URL |
| `GOOGLE_MAPS_API_KEY` | *(empty)* | Google Maps Distance Matrix API key |
| `ROUTING_ALPHA_WEIGHT` | 0.5 | Weight for static distance strategy |
| `ROUTING_LUNA_WEIGHT` | 0.5 | Weight for live traffic strategy |
| `CANDIDATE_HOSPITAL_RADIUS_M` | 50000 | Max search radius for hospitals (meters) |
| `CANDIDATE_HOSPITAL_LIMIT` | 10 | Max number of candidate hospitals |
| `DISPATCH_TIMEOUT_MS` | 30000 | Hospital response timeout (ms) |
| `CORS_ALLOWLIST` | localhost origins | Comma-separated allowed origins |

---

## OSRM Setup (Local)

For the Alpha (static distance) routing strategy:

```bash
# Download OSM data for your region
wget https://download.geofabrik.de/asia/india/telangana-latest.osm.pbf

# Run OSRM via Docker
docker run -t -v $(pwd):/data ghcr.io/project-osrm/osrm-backend osrm-extract -p /opt/car.lua /data/telangana-latest.osm.pbf
docker run -t -v $(pwd):/data ghcr.io/project-osrm/osrm-backend osrm-partition /data/telangana-latest.osrm
docker run -t -v $(pwd):/data ghcr.io/project-osrm/osrm-backend osrm-customize /data/telangana-latest.osrm

# Start OSRM server
docker run -t -p 5000:5000 -v $(pwd):/data ghcr.io/project-osrm/osrm-backend osrm-routed --algorithm mld /data/telangana-latest.osrm
```

OSRM will be available at `http://localhost:5000`. If OSRM is unavailable, the Alpha strategy falls back to Haversine distance.

---

## Socket.io Events

### Namespace: `/hospital`
| Event | Direction | Description |
|---|---|---|
| `incident:offer` | Server → Client | New incident dispatched to this hospital |
| `incident:resolved` | Server → Client | Incident resolved |

### Namespace: `/police`
| Event | Direction | Description |
|---|---|---|
| `incident:accepted` | Server → Client | Incident accepted by hospital (includes location, hospital, nearest police station) |
| `incident:resolved` | Server → Client | Incident resolved |

### Namespace: `/admin`
| Event | Direction | Description |
|---|---|---|
| `incident:escalate` | Server → Client | All hospitals rejected — manual intervention needed |
| `incident:offer` | Server → Client | All incident events (supervisor view) |
| `incident:accepted` | Server → Client | Incident accepted |
| `incident:resolved` | Server → Client | Incident resolved |

---

## API Endpoints

See [openapi.yaml](./openapi.yaml) for full specification.

| Method | Path | Auth | Description |
|---|---|---|---|
| POST | /api/v1/telemetry/crash | HMAC | Ingest crash telemetry |
| GET | /api/v1/incidents | JWT | List active incidents |
| GET | /api/v1/incidents/:id | JWT | Get incident detail |
| POST | /api/v1/incidents/:id/respond | JWT (hospital) | Accept/reject incident |
| GET | /api/v1/hospitals | JWT | List hospitals |
| POST | /api/v1/hospitals | JWT (admin) | Create hospital |
| PUT | /api/v1/hospitals/:id | JWT (admin) | Update hospital |
| DELETE | /api/v1/hospitals/:id | JWT (admin) | Delete hospital |
| GET | /api/v1/police-stations | JWT | List police stations |
| POST | /api/v1/police-stations | JWT (admin) | Create police station |
| PUT | /api/v1/police-stations/:id | JWT (admin) | Update police station |
| DELETE | /api/v1/police-stations/:id | JWT (admin) | Delete police station |
| POST | /api/v1/auth/login | None | Login |
| POST | /api/v1/auth/register | JWT (admin) | Register user |
| GET | /health | None | Health check |

---

## Testing

```bash
# Run all tests
npm test

# Watch mode
npm run test:watch

# Build check
npm run build
```

---

## Project Structure

```
/src
  /config          # env, database, redis, socket configuration
  /models          # Mongoose schemas: Incident, Hospital, PoliceStation, User, AuthUser
  /interfaces      # TypeScript interfaces: IRoutingStrategy, ISeverityClassifier, etc.
  /routes          # Express route definitions
  /controllers     # Request handlers (thin — delegate to services)
  /services
    /ingestion     # Crash payload intake, validation, idempotency
    /routing       # Routing orchestrator with strategy pattern
    /dispatch      # Dispatch cascade state machine
    /notifications # Socket.io + notification fan-out
  /strategies      # Concrete strategy implementations (Alpha, Luna, Heuristic Triage)
  /middleware      # Auth, HMAC, error handler, rate limiter
  /sockets         # Socket.io namespace/room setup
  /utils           # Logger, HMAC, geo, merge utilities
  /jobs            # Background workers (dispatch timeout, stale cleanup)
/tests             # Jest + Supertest tests
```
