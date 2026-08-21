"""
Emergency Operations Platform — Core Backend Ingestion & Simulation Endpoints
"""
import uuid
import json
import random
import logging
from datetime import datetime, timezone
from fastapi import APIRouter, HTTPException, Request, Header, status
from pydantic import BaseModel
from typing import Optional, Dict, Any
from app.database import get_db
from app.config import settings
from app.services.audit_service import log_audit_event

logger = logging.getLogger("emergency_ops.internal_routes")
router = APIRouter(tags=["Internal & Simulation"])

class IngestCrashTelemetryRequest(BaseModel):
    incidentHash: str
    correlationId: Optional[str] = None
    accidentType: str
    locationName: str
    latitude: float
    longitude: float
    severity: str
    speedKmh: Optional[float] = 0.0
    airbagDeployed: Optional[bool] = False
    gForce: Optional[float] = 0.0
    primaryHospitalId: Optional[str] = None

@router.post("/internal/v1/events/crash")
def ingest_crash_from_core_backend(
    req: IngestCrashTelemetryRequest,
    x_service_client_id: Optional[str] = Header(None, alias="X-Service-Client-Id")
):
    """
    Ingests verified crash event from Core Emergency Backend.
    Creates incident record, writes to outbox, and logs audit.
    """
    now_iso = datetime.now(timezone.utc).isoformat()
    inc_id = str(uuid.uuid4())
    cid = req.correlationId or f"EVT-{datetime.now().year}-{uuid.uuid4().hex[:8].upper()}"
    outbox_id = str(uuid.uuid4())
    
    with get_db() as conn:
        cursor = conn.cursor()
        
        # Check idempotency
        cursor.execute("SELECT id FROM incidents WHERE incident_hash = ?", (req.incidentHash,))
        if cursor.fetchone():
            return {"success": True, "message": "Incident already ingested (Idempotent OK).", "incidentHash": req.incidentHash}
            
        cursor.execute("""
            INSERT INTO incidents (
                id, incident_hash, correlation_id, severity, status, accident_type, location_name,
                latitude, longitude, speed_kmh, airbag_deployed, g_force, primary_hospital_id, created_at, updated_at
            ) VALUES (?, ?, ?, ?, 'AWAITING_ACCEPTANCE', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            inc_id, req.incidentHash, cid, req.severity, req.accidentType, req.locationName,
            req.latitude, req.longitude, req.speedKmh, 1 if req.airbagDeployed else 0, req.gForce,
            req.primaryHospitalId or "ORG_HOSP_001", now_iso, now_iso
        ))
        
        payload = {
            "incidentId": inc_id,
            "incidentHash": req.incidentHash,
            "correlationId": cid,
            "severity": req.severity,
            "status": "AWAITING_ACCEPTANCE",
            "locationName": req.locationName,
            "latitude": req.latitude,
            "longitude": req.longitude,
            "timestamp": now_iso
        }
        
        cursor.execute("""
            INSERT INTO outbox_events (id, event_type, aggregate_type, aggregate_id, correlation_id, payload, created_at)
            VALUES (?, 'INCIDENT_CREATED', 'INCIDENT', ?, ?, ?, ?)
        """, (outbox_id, inc_id, cid, json.dumps(payload), now_iso))
        
        log_audit_event(
            action="CORE_CRASH_INGESTED",
            entity="INCIDENT",
            entity_id=inc_id,
            actor_email="core.backend.service@zenith.local",
            correlation_id=cid,
            metadata={"incidentHash": req.incidentHash, "severity": req.severity},
            conn=conn
        )

    return {"success": True, "incidentId": inc_id, "correlationId": cid}

@router.post("/api/ops/trigger-crash")
def simulate_crash_alert():
    """
    Controlled developer/testing crash simulation trigger.
    Disabled in production unless ENABLE_SIMULATION_ENDPOINT=true.
    """
    if not settings.ENABLE_SIMULATION_ENDPOINT:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"error": {"code": "SIMULATION_DISABLED", "message": "Crash simulation endpoint is disabled in production."}}
        )
        
    now_iso = datetime.now(timezone.utc).isoformat()
    inc_id = str(uuid.uuid4())
    cid = f"EVT-{datetime.now().year}-{uuid.uuid4().hex[:8].upper()}"
    hex_id = f"#INC-{random.randint(2100, 9999)}"
    outbox_id = str(uuid.uuid4())
    
    locations = [
        ("FC Road / University Rd Junction", 18.5362, 73.8428),
        ("Camp / MG Road East Corridor", 18.5085, 73.8792),
        ("Koregaon Park Main Rd", 18.5280, 73.8640),
        ("Aundh-Baner Express Link", 18.5492, 73.8291),
        ("Swargate Interchange", 18.4980, 73.8580)
    ]
    loc = random.choice(locations)
    
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO incidents (
                id, incident_hash, correlation_id, severity, status, accident_type, location_name,
                latitude, longitude, speed_kmh, airbag_deployed, g_force, primary_hospital_id, created_at, updated_at
            ) VALUES (?, ?, ?, 'CRITICAL', 'AWAITING_ACCEPTANCE', 'Vehicular High-Speed Impact', ?, ?, ?, 84.5, 1, 4.9, 'ORG_HOSP_001', ?, ?)
        """, (inc_id, hex_id, cid, loc[0], loc[1], loc[2], now_iso, now_iso))
        
        # Create unexamined patient card
        pat_id = f"PAT-{random.randint(3000, 8999)}"
        cursor.execute("""
            INSERT INTO patients (
                id, incident_id, patient_code, name, age, gender, blood_group, emergency_contact,
                diagnosis, detailed_diagnosis, condition, treatment_status, admission_status,
                department, responsible_doctor, current_lat, current_lon, created_at, updated_at
            ) VALUES (?, ?, ?, 'Emergency Accident Victim', 32, 'Male', 'O+', '+91 98450 XXXXX',
                      'High-Speed Crash Trauma', 'Poly-trauma pending ER assessment',
                      'Critical (Awaiting Triage)', 'In Transit to ER', 'Pending Intake',
                      'Emergency Medicine', 'Dr. Ananya Mehta', ?, ?, ?, ?)
        """, (pat_id, inc_id, pat_id, loc[1], loc[2], now_iso, now_iso))
        
        payload = {
            "incidentId": inc_id,
            "incidentHash": hex_id,
            "correlationId": cid,
            "severity": "CRITICAL",
            "status": "AWAITING_ACCEPTANCE",
            "locationName": loc[0],
            "latitude": loc[1],
            "longitude": loc[2],
            "speedKmh": 84.5,
            "airbagDeployed": True,
            "patientName": "Emergency Accident Victim",
            "timestamp": now_iso
        }
        
        cursor.execute("""
            INSERT INTO outbox_events (id, event_type, aggregate_type, aggregate_id, correlation_id, payload, created_at)
            VALUES (?, 'NEW_CRASH_ALERT', 'INCIDENT', ?, ?, ?, ?)
        """, (outbox_id, inc_id, cid, json.dumps(payload), now_iso))
        
        # Notification
        cursor.execute("""
            INSERT INTO notifications (id, recipient_role, organization_id, event_type, title, message, entity_ref, created_at)
            VALUES (?, 'HOSPITAL_STAFF', 'ORG_HOSP_001', 'NEW_CRASH_ALERT', ?, ?, ?, ?)
        """, (str(uuid.uuid4()), f"Urgent Emergency Alert {hex_id}", f"Critical crash on {loc[0]}. Accept or reject.", inc_id, now_iso))
        
        log_audit_event(
            action="SIMULATION_CRASH_TRIGGERED",
            entity="INCIDENT",
            entity_id=inc_id,
            actor_email="ops.simulator@zenith.local",
            correlation_id=cid,
            metadata={"incidentHash": hex_id, "location": loc[0]},
            conn=conn
        )

    return {"success": True, "incident": payload}
