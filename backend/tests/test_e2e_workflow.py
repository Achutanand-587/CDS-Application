"""
Automated Test Suite — End-to-End Logical Emergency Operations Scenario
"""
import uuid
import pytest
from datetime import datetime, timezone
from fastapi.testclient import TestClient
from app.main import app
from app.database import init_db, get_db
from app.seed import seed_database
from app.auth.security import hash_token

client = TestClient(app)

@pytest.fixture(autouse=True)
def setup_db():
    init_db()
    seed_database()

def test_full_emergency_operations_e2e_workflow():
    unique_suffix = uuid.uuid4().hex[:6]
    test_email = f"dr.rohit_{unique_suffix}@citycare.local"
    test_staff_id = f"MED-CC-{unique_suffix.upper()}"
    
    # 1. Registration
    reg_resp = client.post("/api/v1/auth/register/hospital", json={
        "fullName": "Dr. Rohit Deshmukh",
        "email": test_email,
        "mobile": "+91 98450 77889",
        "password": "Emergency@2026",
        "organizationId": "ORG_HOSP_001",
        "emergencyDept": "Emergency & Trauma",
        "medicalDesignation": "Trauma Fellow",
        "medicalStaffId": test_staff_id,
        "licenseId": "MCI-MH-99210"
    })
    assert reg_resp.status_code == 200
    assert reg_resp.json()["success"] is True

    # 2. Extract OTP from database to simulate user reading email
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT id FROM users WHERE email = ?", (test_email,))
        user = cursor.fetchone()
        assert user is not None
        
        # Set known OTP hash for verification
        test_otp = "882104"
        test_otp_hash = hash_token(test_otp)
        cursor.execute("UPDATE email_verification_codes SET code_hash = ? WHERE email = ?", (test_otp_hash, test_email))

    # Verify OTP
    verify_resp = client.post("/api/v1/auth/verify-otp", json={
        "email": test_email,
        "otp": test_otp
    })
    assert verify_resp.status_code == 200
    assert verify_resp.json()["status"] == "PENDING_ORGANIZATION_APPROVAL"

    # 3. Organization Admin Approves User
    admin_login = client.post("/api/v1/auth/login", json={
        "identifier": "admin@citycare.local",
        "password": "Emergency@2026"
    })
    assert admin_login.status_code == 200
    admin_token = admin_login.json()["token"]
    
    approve_resp = client.post(
        f"/api/v1/organization/members/{user['id']}/action",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"userId": user["id"], "action": "APPROVE", "reason": "Verified credentials with state medical registry."}
    )
    assert approve_resp.status_code == 200
    assert approve_resp.json()["status"] == "ACTIVE"

    # 4. Login as newly approved Doctor
    doctor_login = client.post("/api/v1/auth/login", json={
        "identifier": test_email,
        "password": "Emergency@2026"
    })
    assert doctor_login.status_code == 200
    doctor_token = doctor_login.json()["token"]
    doctor_headers = {"Authorization": f"Bearer {doctor_token}"}

    # 5. Hospital views active incident and accepts emergency
    # Create fresh incident for this E2E test
    test_inc_id = f"INC_E2E_{unique_suffix}"
    test_hash = f"#INC-{unique_suffix.upper()}"
    test_cid = f"EVT-2026-{unique_suffix.upper()}"
    now_iso = datetime.now(timezone.utc).isoformat()
    
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO incidents (
                id, incident_hash, correlation_id, severity, status, accident_type, location_name,
                latitude, longitude, primary_hospital_id, created_at, updated_at
            ) VALUES (?, ?, ?, 'CRITICAL', 'AWAITING_ACCEPTANCE', 'Multi-Car Pileup', 'FC Road', 18.5362, 73.8428, 'ORG_HOSP_001', ?, ?)
        """, (test_inc_id, test_hash, test_cid, now_iso, now_iso))

    accept_resp = client.post(
        f"/api/v1/hospital/incidents/{test_inc_id}/accept",
        headers=doctor_headers,
        json={"icuBayAssigned": "ICU Trauma Bay #2 Reserved", "notes": "Trauma team scrubbed in"}
    )
    assert accept_resp.status_code == 200
    assert accept_resp.json()["success"] is True

    # 6. Police logs in and verifies incident is accepted
    police_login = client.post("/api/v1/auth/login", json={
        "identifier": "inspector.vikram@police.local",
        "password": "Emergency@2026"
    })
    assert police_login.status_code == 200
    police_token = police_login.json()["token"]
    police_headers = {"Authorization": f"Bearer {police_token}"}

    pol_dash = client.get("/api/v1/police/dashboard", headers=police_headers)
    assert pol_dash.status_code == 200
    accepted_incidents = pol_dash.json()["acceptedIncidents"]
    assert any(i["id"] == test_inc_id or i["incident_hash"] == test_hash for i in accepted_incidents)

    # 7. Police assigns Patrol Unit 402
    assign_resp = client.post(
        "/api/v1/police/patrols/assign",
        headers=police_headers,
        json={"incidentId": test_inc_id, "patrolId": "PATROL_402", "notes": "Clear green corridor to FC Road."}
    )
    assert assign_resp.status_code == 200
    assert assign_resp.json()["data"]["status"] == "PATROL_ASSIGNED"

    # 8. Verify audit trail has recorded all operations
    audit_resp = client.get("/api/v1/audit/logs", headers=police_headers)
    assert audit_resp.status_code == 200
    logs = audit_resp.json()["logs"]
    assert len(logs) > 0
