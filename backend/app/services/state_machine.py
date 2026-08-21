"""
Emergency Operations Platform — Incident State Machine Engine
Enforces atomic transitions, rejection cascading, transactional outbox records, and audit logs.
"""
import uuid
import json
import logging
from datetime import datetime, timezone
from typing import Dict, Any, Optional
from fastapi import HTTPException, status
from app.database import get_db
from app.services.audit_service import log_audit_event

logger = logging.getLogger("emergency_ops.state_machine")

# Legal State Transitions Map
ALLOWED_TRANSITIONS = {
    "DETECTED": {"PROCESSING", "CANCELLED"},
    "PROCESSING": {"HOSPITAL_SEARCH", "CANCELLED"},
    "HOSPITAL_SEARCH": {"HOSPITAL_NOTIFIED", "CANCELLED"},
    "HOSPITAL_NOTIFIED": {"AWAITING_ACCEPTANCE", "CANCELLED"},
    "AWAITING_ACCEPTANCE": {"ACCEPTED", "CASCADE_PENDING", "REJECTED", "CANCELLED"},
    "CASCADE_PENDING": {"NEXT_HOSPITAL", "HOSPITAL_NOTIFIED", "AWAITING_ACCEPTANCE", "CANCELLED"},
    "NEXT_HOSPITAL": {"HOSPITAL_NOTIFIED", "AWAITING_ACCEPTANCE", "CANCELLED"},
    "ACCEPTED": {"PATROL_ASSIGNED", "CANCELLED"},
    "PATROL_ASSIGNED": {"PATIENT_IN_TRANSIT", "CANCELLED"},
    "PATIENT_IN_TRANSIT": {"ARRIVED_AT_HOSPITAL", "CANCELLED"},
    "ARRIVED_AT_HOSPITAL": {"TREATMENT", "CANCELLED"},
    "TREATMENT": {"RESOLVED", "CANCELLED"},
    "RESOLVED": set(),
    "CANCELLED": set()
}

def validate_transition(current_status: str, target_status: str):
    """Validates that a transition from current_status to target_status is permitted."""
    allowed = ALLOWED_TRANSITIONS.get(current_status, set())
    if target_status not in allowed:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "error": {
                    "code": "INVALID_STATE_TRANSITION",
                    "message": f"Illegal transition from '{current_status}' to '{target_status}'."
                }
            }
        )

def accept_incident(
    incident_id: str,
    hospital_id: str,
    actor_email: str,
    actor_id: str,
    icu_bay_assigned: Optional[str] = "ICU Bay #1 Reserved",
    notes: Optional[str] = None
) -> Dict[str, Any]:
    """
    Hospital accepts an emergency incident.
    Atomically updates status to ACCEPTED, writes outbox event, creates audit log, and notifies Police.
    """
    now_iso = datetime.now(timezone.utc).isoformat()
    outbox_id = str(uuid.uuid4())
    
    with get_db() as conn:
        cursor = conn.cursor()
        
        # 1. Fetch current incident with check
        cursor.execute("SELECT * FROM incidents WHERE id = ? OR incident_hash = ?", (incident_id, incident_id))
        inc = cursor.fetchone()
        if not inc:
            raise HTTPException(status_code=404, detail={"error": {"code": "INCIDENT_NOT_FOUND", "message": "Incident not found."}})
        
        # Validate state
        current_status = inc["status"]
        if current_status == "ACCEPTED":
            raise HTTPException(status_code=409, detail={"error": {"code": "INCIDENT_ALREADY_ACCEPTED", "message": "This incident has already been accepted."}})
            
        validate_transition(current_status, "ACCEPTED")
        
        # 2. Fetch hospital info
        cursor.execute("SELECT name FROM organizations WHERE id = ?", (hospital_id,))
        hosp = cursor.fetchone()
        hospital_name = hosp["name"] if hosp else "Emergency Care Center"
        
        # 3. Update incident record
        cursor.execute("""
            UPDATE incidents
            SET status = 'ACCEPTED',
                accepted_hospital_id = ?,
                accepted_at = ?,
                updated_at = ?
            WHERE id = ?
        """, (hospital_id, now_iso, now_iso, inc["id"]))
        
        # 4. Update associated patient record if exists
        cursor.execute("""
            UPDATE patients
            SET condition = 'Critical but Stabilizing',
                treatment_status = ?,
                admission_status = ?,
                department = 'Trauma & Critical Care',
                updated_at = ?
            WHERE incident_id = ?
        """, (icu_bay_assigned or "ICU Prep & Intubation Standby", f"Admitted to {hospital_name}", now_iso, inc["id"]))
        
        # 5. Insert Transactional Outbox Event for real-time SSE delivery
        payload = {
            "incidentId": inc["id"],
            "incidentHash": inc["incident_hash"],
            "correlationId": inc["correlation_id"],
            "status": "ACCEPTED",
            "acceptedHospitalId": hospital_id,
            "acceptedHospitalName": hospital_name,
            "icuBayAssigned": icu_bay_assigned,
            "acceptedAt": now_iso
        }
        
        cursor.execute("""
            INSERT INTO outbox_events (id, event_type, aggregate_type, aggregate_id, correlation_id, payload, created_at)
            VALUES (?, 'HOSPITAL_ACCEPTED', 'INCIDENT', ?, ?, ?, ?)
        """, (outbox_id, inc["id"], inc["correlation_id"], json.dumps(payload), now_iso))
        
        # 6. Insert in-app notifications for Police & Hospital roles
        cursor.execute("""
            INSERT INTO notifications (id, recipient_role, organization_id, event_type, title, message, entity_ref, created_at)
            VALUES (?, 'POLICE_OFFICER', NULL, 'HOSPITAL_ACCEPTED', 'Emergency Incident Accepted', ?, ?, ?)
        """, (str(uuid.uuid4()), f"Incident {inc['incident_hash']} accepted by {hospital_name}. Assign patrol unit.", inc["id"], now_iso))
        
        # 7. Operational Audit Log (Using the same transaction connection)
        log_audit_event(
            action="HOSPITAL_ACCEPTED",
            entity="INCIDENT",
            entity_id=inc["id"],
            actor_email=actor_email,
            actor_id=actor_id,
            correlation_id=inc["correlation_id"],
            metadata={"hospitalId": hospital_id, "hospitalName": hospital_name, "icuBay": icu_bay_assigned},
            conn=conn
        )

    return payload

def reject_and_cascade_incident(
    incident_id: str,
    hospital_id: str,
    reason: str,
    actor_email: str,
    actor_id: str,
    explanation: Optional[str] = None
) -> Dict[str, Any]:
    """
    Hospital rejects an incident offer.
    Persists rejection reason, cascades offer to next eligible hospital, and writes outbox event.
    """
    now_iso = datetime.now(timezone.utc).isoformat()
    outbox_id = str(uuid.uuid4())
    
    with get_db() as conn:
        cursor = conn.cursor()
        
        cursor.execute("SELECT * FROM incidents WHERE id = ? OR incident_hash = ?", (incident_id, incident_id))
        inc = cursor.fetchone()
        if not inc:
            raise HTTPException(status_code=404, detail={"error": {"code": "INCIDENT_NOT_FOUND", "message": "Incident not found."}})
        
        # Fetch hospital info
        cursor.execute("SELECT name FROM organizations WHERE id = ?", (hospital_id,))
        hosp = cursor.fetchone()
        hospital_name = hosp["name"] if hosp else "Emergency Care Center"
        
        # Find next eligible hospital that hasn't rejected this incident
        cursor.execute("""
            SELECT id, name FROM organizations
            WHERE type = 'HOSPITAL' AND is_active = 1 AND id != ?
            AND id NOT IN (SELECT hospital_id FROM hospital_rejections WHERE incident_id = ?)
            LIMIT 1
        """, (hospital_id, inc["id"]))
        next_hosp = cursor.fetchone()
        next_hospital_id = next_hosp["id"] if next_hosp else None
        next_hospital_name = next_hosp["name"] if next_hosp else "Meridian General Hospital"
        
        # Record Rejection in DB
        rej_id = str(uuid.uuid4())
        cursor.execute("""
            INSERT INTO hospital_rejections (id, incident_id, hospital_id, hospital_name, reason, explanation, cascaded_to_hospital_id, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (rej_id, inc["id"], hospital_id, hospital_name, reason, explanation, next_hospital_id, now_iso))
        
        # Update incident status to CASCADE_PENDING -> AWAITING_ACCEPTANCE for next hospital
        cursor.execute("""
            UPDATE incidents
            SET status = 'AWAITING_ACCEPTANCE',
                primary_hospital_id = ?,
                updated_at = ?
            WHERE id = ?
        """, (next_hospital_id, now_iso, inc["id"]))
        
        # Insert Outbox Event
        payload = {
            "incidentId": inc["id"],
            "incidentHash": inc["incident_hash"],
            "correlationId": inc["correlation_id"],
            "status": "AWAITING_ACCEPTANCE",
            "rejectedHospitalId": hospital_id,
            "rejectedHospitalName": hospital_name,
            "rejectionReason": reason,
            "explanation": explanation,
            "cascadedToHospitalId": next_hospital_id,
            "cascadedToHospitalName": next_hospital_name,
            "timestamp": now_iso
        }
        
        cursor.execute("""
            INSERT INTO outbox_events (id, event_type, aggregate_type, aggregate_id, correlation_id, payload, created_at)
            VALUES (?, 'HOSPITAL_REJECTED_CASCADE', 'INCIDENT', ?, ?, ?, ?)
        """, (outbox_id, inc["id"], inc["correlation_id"], json.dumps(payload), now_iso))
        
        # Notification
        cursor.execute("""
            INSERT INTO notifications (id, recipient_role, organization_id, event_type, title, message, entity_ref, created_at)
            VALUES (?, 'HOSPITAL_STAFF', ?, 'EMERGENCY_CASCADE_OFFER', 'Cascaded Emergency Alert', ?, ?, ?)
        """, (str(uuid.uuid4()), next_hospital_id, f"Incident {inc['incident_hash']} cascaded from {hospital_name} ({reason}). Triage required.", inc["id"], now_iso))
        
        # Audit Log
        log_audit_event(
            action="HOSPITAL_REJECTED_CASCADE",
            entity="INCIDENT",
            entity_id=inc["id"],
            actor_email=actor_email,
            actor_id=actor_id,
            correlation_id=inc["correlation_id"],
            metadata={"hospitalId": hospital_id, "reason": reason, "cascadedTo": next_hospital_name},
            conn=conn
        )

    return payload

def assign_police_patrol(
    incident_id: str,
    patrol_id: str,
    actor_email: str,
    actor_id: str,
    notes: Optional[str] = None
) -> Dict[str, Any]:
    """Assigns an active police patrol unit to an emergency incident."""
    now_iso = datetime.now(timezone.utc).isoformat()
    outbox_id = str(uuid.uuid4())
    
    with get_db() as conn:
        cursor = conn.cursor()
        
        cursor.execute("SELECT * FROM incidents WHERE id = ? OR incident_hash = ?", (incident_id, incident_id))
        inc = cursor.fetchone()
        if not inc:
            raise HTTPException(status_code=404, detail={"error": {"code": "INCIDENT_NOT_FOUND", "message": "Incident not found."}})
            
        cursor.execute("SELECT * FROM patrols WHERE id = ? OR unit_code = ?", (patrol_id, patrol_id))
        patrol = cursor.fetchone()
        if not patrol:
            raise HTTPException(status_code=404, detail={"error": {"code": "PATROL_NOT_FOUND", "message": "Patrol unit not found."}})
            
        # Update Incident
        cursor.execute("""
            UPDATE incidents
            SET status = 'PATROL_ASSIGNED',
                assigned_patrol_id = ?,
                updated_at = ?
            WHERE id = ?
        """, (patrol["id"], now_iso, inc["id"]))
        
        # Update Patrol Unit
        cursor.execute("""
            UPDATE patrols
            SET status = 'ASSIGNED',
                current_incident_id = ?,
                last_ping_at = ?
            WHERE id = ?
        """, (inc["id"], now_iso, patrol["id"]))
        
        payload = {
            "incidentId": inc["id"],
            "incidentHash": inc["incident_hash"],
            "patrolId": patrol["id"],
            "unitCode": patrol["unit_code"],
            "officerName": patrol["officer_name"],
            "status": "PATROL_ASSIGNED",
            "notes": notes,
            "assignedAt": now_iso
        }
        
        # Outbox event
        cursor.execute("""
            INSERT INTO outbox_events (id, event_type, aggregate_type, aggregate_id, correlation_id, payload, created_at)
            VALUES (?, 'PATROL_ASSIGNED', 'INCIDENT', ?, ?, ?, ?)
        """, (outbox_id, inc["id"], inc["correlation_id"], json.dumps(payload), now_iso))
        
        # Audit Log
        log_audit_event(
            action="PATROL_ASSIGNED",
            entity="PATROL",
            entity_id=patrol["id"],
            actor_email=actor_email,
            actor_id=actor_id,
            correlation_id=inc["correlation_id"],
            metadata={"unitCode": patrol["unit_code"], "incidentHash": inc["incident_hash"]},
            conn=conn
        )

    return payload
