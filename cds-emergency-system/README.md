# Project Zenith — Crash Detection & Emergency Response System (CDS)

> **Multi-Network Emergency Response, Dynamic Triage, & Real-Time Tactical Command Network.**

---

## 📌 Architecture Overview

```
                        +----------------------------------------+
                        |  Vehicle Hardware / BLE Sensors / ADAS |
                        +----------------------------------------+
                                            |
                                  [HMAC Authenticated POST]
                                            v
     +-----------------------------------------------------------------------------+
     |                              Ingestion Engine                               |
     |                     Deduplication & Idempotency (Redis)                     |
     +-----------------------------------------------------------------------------+
                                            |
                                            v
     +-----------------------------------------------------------------------------+
     |                             Routing Orchestrator                            |
     |         +---------------------------------+---------------------------+     |
     |         | Alpha (OSRM / Static Distance)  | Luna (Google Map ETA / Live Traffic) |     |
     |         +---------------------------------+---------------------------+     |
     |                                      |                                      |
     |                              Weighted Merge                                 |
     +-----------------------------------------------------------------------------+
                                            |
                                            v
     +-----------------------------------------------------------------------------+
     |                       Dispatch Cascade State Machine                        |
     |               Hospital #1 (Accept/Reject) -> Cascades to Hospital #2        |
     +-----------------------------------------------------------------------------+
                                            |
                        +-------------------+-------------------+
                        | (Socket.io Real-Time Push Stream)     |
                        v                                       v
         +-----------------------------+         +-----------------------------+
         | 🏥 Hospital Triage Command  |         | 🚔 Police Control Terminal  |
         +-----------------------------+         +-----------------------------+
```

---

## 📂 Repository Directory Structure

```
cds-emergency-system/
├── .gitignore                      # Git exclusion rules for Node, and build artifacts
├── .env.example                    # Template for environment configuration variables
├── docker-compose.yml              # Multi-container Docker orchestration manifest
├── LICENSE                         # MIT License
├── README.md                       # Main repository documentation
│
├── dashboard/                      # Multi-Role Web Operations Dashboard UI
│   ├── index.html                  # Main HTML view (Hospital Triage, Police, DB Arch views)
│   ├── app.js                      # Dynamic Controller, Leaflet maps, Socket.io client bridge
│   └── styles.css                  # Obsidian Enterprise Design System CSS
│
└── backend/                        # Backend Services Directory
    ├── cds-backend/                # Production TypeScript Express REST & WebSocket API (Port 4000)
    │   ├── src/                    # Models, Controllers, Middleware, Services, Sockets
    │   ├── tests/                  # Jest integration & unit test suite
    │   ├── Dockerfile              # Docker container setup for API gateway
    │   ├── openapi.yaml            # OpenAPI 3.0 API Specification
    │   ├── package.json            # Node.js dependencies & scripts
    │   └── tsconfig.json           # TypeScript build configuration
    │
    └── ops-backend/                # Real-Time Operations & DB Isolation Socket Server (Port 3000)
        ├── server.js               # Standalone Express + Socket.io Server
        ├── start_backend.ps1       # PowerShell launcher script
        ├── middleware/             # Security & HMAC verification middleware
        ├── models/                 # Operations Database schema models
        └── package.json            # Dependencies for standalone ops server
```

---

## 🚀 Quick Start Guide

### Prerequisites
- **Node.js**: v20.0.0 or higher
- **MongoDB**: v7.0+ (Local or MongoDB Atlas)
- **Redis**: v7.0+ (Local or Docker)

---

### 1. Operations Server & Dashboard (Port 3000)

```bash
# Navigate to operations backend directory
cd backend/ops-backend

# Install dependencies
npm install

# Start server
node server.js
```
- Open `dashboard/index.html` in your browser or serve via Live Server (`http://127.0.0.1:5500/dashboard/index.html`).

---

### 2. Production API Server (Port 4000)

```bash
# Navigate to TypeScript backend directory
cd backend/cds-backend

# Install dependencies
npm install

# Copy environment template
cp .env.example .env

# Seed database with demo hospitals & police stations
npm run seed

# Run in development mode
npm run dev
```

---

## 🐳 Docker Deployment

Run services using Docker Compose:

```bash
docker-compose up --build
```

---

## 📜 License

This project is licensed under the [MIT License](LICENSE).
