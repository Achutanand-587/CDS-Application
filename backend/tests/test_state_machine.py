"""
Automated Test Suite — Incident State Machine Transitions & Rejection Cascade
"""
import uuid
import pytest
from datetime import datetime, timezone
from fastapi import HTTPException
from app.database import init_db, get_db
from app.seed import seed_database
from app.services.state_machine import (
    validate_transition, accept_incident,
    reject_and_cascade_incident, assign_police_patrol
)

@pytest.fixture(autouse=True)
def setup_db():
    init_db()
    seed_database()

def test_valid_state_transitions():
    validate_transition("AWAITING_ACCEPTANCE", "ACCEPTED")
    validate_transition("ACCEPTED", "PATROL_ASSIGNED")
    validate_transition("PATROL_ASSIGNED", "PATIENT_IN_TRANSIT")
    validate_transition("PATIENT_IN_TRANSIT", "ARRIVED_AT_HOSPITAL")
    validate_transition("ARRIVED_AT_HOSPITAL", "TREATMENT")
    validate_transition("TREATMENT", "RESOLVED")

def test_invalid_state_transition_raises_409():
    with pytest.raises(HTTPException) as exc_info:
        validate_transition("AWAITING_ACCEPTANCE", "RESOLVED")
    assert exc_info.value.status_code == 409

def test_hospital_acceptance_workflow():
    now_iso = datetime.now(timezone.utc).isoformat()
    test_inc_id = f"INC_TEST_{uuid.uuid4().hex[:6]}"
    test_hash = f"#INC-{uuid.uuid4().hex[:4].upper()}"
    test_cid = f"EVT-2026-{uuid.uuid4().hex[:6].upper()}"
    
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO incidents (
                id, incident_hash, correlation_id, severity, status, accident_type, location_name,
                latitude, longitude, primary_hospital_id, created_at, updated_at
            ) VALUES (?, ?, ?, 'CRITICAL', 'AWAITING_ACCEPTANCE', 'Crash Collision', 'FC Road', 18.5362, 73.8428, 'ORG_HOSP_001', ?, ?)
        """, (test_inc_id, test_hash, test_cid, now_iso, now_iso))

    result = accept_incident(
        incident_id=test_inc_id,
        hospital_id="ORG_HOSP_001",
        actor_email="dr.ananya@citycare.local",
        actor_id="USR_HOSP_01",
        icu_bay_assigned="ICU Bay #4 Reserved"
    )
    assert result["status"] == "ACCEPTED"
    assert result["acceptedHospitalId"] == "ORG_HOSP_001"
    
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT status, accepted_hospital_id FROM incidents WHERE id = ?", (test_inc_id,))
        row = cursor.fetchone()
        assert row["status"] == "ACCEPTED"
        assert row["accepted_hospital_id"] == "ORG_HOSP_001"
        
        # Verify Outbox record
        cursor.execute("SELECT * FROM outbox_events WHERE aggregate_id = ? AND event_type = 'HOSPITAL_ACCEPTED'", (test_inc_id,))
        outbox = cursor.fetchone()
        assert outbox is not None

def test_hospital_rejection_and_cascade():
    now_iso = datetime.now(timezone.utc).isoformat()
    test_inc_id = f"INC_TEST_{uuid.uuid4().hex[:6]}"
    test_hash = f"#INC-{uuid.uuid4().hex[:4].upper()}"
    test_cid = f"EVT-2026-{uuid.uuid4().hex[:6].upper()}"
    
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO incidents (
                id, incident_hash, correlation_id, severity, status, accident_type, location_name,
                latitude, longitude, primary_hospital_id, created_at, updated_at
            ) VALUES (?, ?, ?, 'HIGH', 'AWAITING_ACCEPTANCE', 'Side Collision', 'FC Road', 18.5362, 73.8428, 'ORG_HOSP_001', ?, ?)
        """, (test_inc_id, test_hash, test_cid, now_iso, now_iso))

    result = reject_and_cascade_incident(
        incident_id=test_inc_id,
        hospital_id="ORG_HOSP_001",
        reason="ICU_CAPACITY_UNAVAILABLE",
        actor_email="dr.ananya@citycare.local",
        actor_id="USR_HOSP_01",
        explanation="All 16 ICU bays currently occupied."
    )
    assert result["rejectionReason"] == "ICU_CAPACITY_UNAVAILABLE"
    assert result["cascadedToHospitalId"] is not None
    assert result["cascadedToHospitalId"] != "ORG_HOSP_001"
    
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM hospital_rejections WHERE incident_id = ?", (test_inc_id,))
        rej = cursor.fetchone()
        assert rej is not None
        assert rej["reason"] == "ICU_CAPACITY_UNAVAILABLE"

def test_police_patrol_assignment():
    now_iso = datetime.now(timezone.utc).isoformat()
    test_inc_id = f"INC_TEST_{uuid.uuid4().hex[:6]}"
    test_hash = f"#INC-{uuid.uuid4().hex[:4].upper()}"
    test_cid = f"EVT-2026-{uuid.uuid4().hex[:6].upper()}"
    
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO incidents (
                id, incident_hash, correlation_id, severity, status, accident_type, location_name,
                latitude, longitude, primary_hospital_id, accepted_hospital_id, created_at, updated_at
            ) VALUES (?, ?, ?, 'HIGH', 'ACCEPTED', 'Van Collision', 'Camp Road', 18.5085, 73.8792, 'ORG_HOSP_001', 'ORG_HOSP_001', ?, ?)
        """, (test_inc_id, test_hash, test_cid, now_iso, now_iso))

    result = assign_police_patrol(
        incident_id=test_inc_id,
        patrol_id="PATROL_402",
        actor_email="inspector.vikram@police.local",
        actor_id="USR_POL_01"
    )
    assert result["status"] == "PATROL_ASSIGNED"
    assert result["unitCode"] == "Patrol Unit 402"
