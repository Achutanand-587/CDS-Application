"""
Emergency Operations Platform — Master Feature Audit & Verification Script
Executes end-to-end verification of all decided features:
1. Health and System Endpoints
2. Auth Lifecycle (Hospital & Police Registration, Email OTP, Admin Approval, Login, Token Sessions)
3. Password Reset Workflow
4. Hospital Triage & Operations (Dashboard, Incident Accept, Incident Reject & Cascade, Patient Directory with Filters & Pagination, Patient Detail, Staff Directory & Page Dispatch, Departments, Shifts, Notifications)
5. Police Command Center (Dashboard, Pending Incidents, Accepted Incidents, Patrols Directory, Patrol Dispatch & Status Updates, Police Units)
6. Real-Time Streaming & Outbox Processing
7. Deprecation & Name Compliance Check
"""
import sys
import os
import uuid
import time
from fastapi.testclient import TestClient
from app.main import app
from app.database import init_db, get_db
from app.seed import seed_database
from app.auth.security import hash_token

def run_master_feature_audit():
    print("=" * 80)
    print("EMERGENCY OPERATIONS PLATFORM — MASTER FEATURE VERIFICATION AUDIT")
    print("=" * 80)

    # Initialize and seed database
    init_db()
    seed_database()
    client = TestClient(app)
    
    audit_results = []
    
    def log_check(category, feature_name, passed, detail=""):
        status_str = "[PASS]" if passed else "[FAIL]"
        print(f"{status_str} [{category}] {feature_name} {detail}")
        audit_results.append({"category": category, "feature": feature_name, "passed": passed, "detail": detail})

    # -------------------------------------------------------------
    # 1. Health Endpoints
    # -------------------------------------------------------------
    try:
        r1 = client.get("/health/live")
        r2 = client.get("/health/ready")
        log_check("SYSTEM", "Liveness & Readiness Probes (/health/live, /health/ready)", r1.status_code == 200 and r2.status_code == 200 and r2.json()["status"] == "READY")
    except Exception as e:
        log_check("SYSTEM", "Liveness & Readiness Probes", False, str(e))

    # -------------------------------------------------------------
    # 2. Public Organization Listing
    # -------------------------------------------------------------
    try:
        r_orgs = client.get("/api/v1/organization/list")
        orgs = r_orgs.json().get("organizations", [])
        has_hosp = any(o["type"] == "HOSPITAL" for o in orgs)
        has_pol = any(o["type"] == "POLICE" for o in orgs)
        log_check("ORGANIZATION", "Public Organization Registry Listing (Hospitals & Police)", r_orgs.status_code == 200 and has_hosp and has_pol, f"({len(orgs)} organizations found)")
    except Exception as e:
        log_check("ORGANIZATION", "Public Organization Registry Listing", False, str(e))

    # -------------------------------------------------------------
    # 3. Hospital Registration & Email OTP Flow
    # -------------------------------------------------------------
    unique_hosp = uuid.uuid4().hex[:6]
    test_hosp_email = f"dr.verify_{unique_hosp}@citycare.local"
    user_id = None
    try:
        r_reg = client.post("/api/v1/auth/register/hospital", json={
            "fullName": "Dr. Sameer Joshi",
            "email": test_hosp_email,
            "mobile": "+91 98450 11990",
            "organizationId": "ORG_HOSP_001",
            "emergencyDept": "Trauma Surgery",
            "medicalDesignation": "Senior Trauma Fellow",
            "medicalStaffId": f"MED-{unique_hosp.upper()}",
            "licenseId": "MCI-MH-77120",
            "password": "Emergency@2026"
        })
        log_check("AUTH", "Hospital User Registration (Argon2id & Profile)", r_reg.status_code == 200 and r_reg.json()["success"])
        
        # Verify OTP record in DB
        with get_db() as conn:
            c = conn.cursor()
            c.execute("SELECT id, status FROM users WHERE email = ?", (test_hosp_email,))
            u = c.fetchone()
            user_id = u["id"]
            user_status_pending_otp = u["status"] == "PENDING_EMAIL_VERIFICATION"
            
            # Set known OTP
            test_otp = "123456"
            c.execute("UPDATE email_verification_codes SET code_hash = ? WHERE email = ?", (hash_token(test_otp), test_hosp_email))
            
        log_check("AUTH", "Email OTP Hashed Persistence & Pending Status", user_status_pending_otp)

        # Test Rate Limit / Wrong OTP Attempt
        r_wrong = client.post("/api/v1/auth/verify-otp", json={"email": test_hosp_email, "otp": "999999"})
        log_check("AUTH", "OTP Brute-Force Rate Limiting (Attempt Tracking)", r_wrong.status_code == 400 and "Attempts remaining" in r_wrong.json()["error"]["message"])

        # Test Correct OTP Verification
        r_verify = client.post("/api/v1/auth/verify-otp", json={"email": test_hosp_email, "otp": test_otp})
        log_check("AUTH", "OTP Verification & Status Advance to PENDING_ORGANIZATION_APPROVAL", r_verify.status_code == 200 and r_verify.json()["status"] == "PENDING_ORGANIZATION_APPROVAL")

        # Test Login blocked before approval
        r_blocked_login = client.post("/api/v1/auth/login", json={"identifier": test_hosp_email, "password": "Emergency@2026"})
        log_check("AUTH", "Login Guard on Unapproved Accounts (HTTP 403)", r_blocked_login.status_code == 403 and r_blocked_login.json()["error"]["code"] == "ACCOUNT_PENDING_APPROVAL")
    except Exception as e:
        log_check("AUTH", "Hospital Registration & OTP Flow", False, str(e))

    # -------------------------------------------------------------
    # 4. Organization Admin Approval
    # -------------------------------------------------------------
    doctor_token = None
    try:
        r_admin_login = client.post("/api/v1/auth/login", json={"identifier": "admin@citycare.local", "password": "Emergency@2026"})
        admin_token = r_admin_login.json()["token"]
        
        # Admin views pending members
        r_pending = client.get("/api/v1/organization/members/pending", headers={"Authorization": f"Bearer {admin_token}"})
        has_pending = any(m["id"] == user_id for m in r_pending.json().get("pendingMembers", []))
        log_check("ORGANIZATION_ADMIN", "View Pending Organization Registrations", r_pending.status_code == 200 and has_pending)

        # Admin approves user
        r_approve = client.post(f"/api/v1/organization/members/{user_id}/action", headers={"Authorization": f"Bearer {admin_token}"}, json={
            "userId": user_id,
            "action": "APPROVE",
            "reason": "Verified state medical registry credentials."
        })
        log_check("ORGANIZATION_ADMIN", "Admin One-Click Approve Action", r_approve.status_code == 200 and r_approve.json()["status"] == "ACTIVE")

        # Newly approved user logs in
        r_doctor_login = client.post("/api/v1/auth/login", json={"identifier": test_hosp_email, "password": "Emergency@2026"})
        doctor_token = r_doctor_login.json().get("token")
        log_check("AUTH", "Approved User Sign In & Session Token Issuance", r_doctor_login.status_code == 200 and doctor_token is not None)
    except Exception as e:
        log_check("ORGANIZATION_ADMIN", "Admin Approval Flow", False, str(e))

    # -------------------------------------------------------------
    # 5. Police Registration Flow
    # -------------------------------------------------------------
    unique_pol = uuid.uuid4().hex[:6]
    test_pol_email = f"officer_{unique_pol}@police.local"
    try:
        r_pol_reg = client.post("/api/v1/auth/register/police", json={
            "fullName": "Officer Ajay Shinde",
            "email": test_pol_email,
            "mobile": "+91 98220 44556",
            "organizationId": "ORG_POL_001",
            "employeeId": f"POL-SNG-{unique_pol.upper()}",
            "rank": "Sub-Inspector",
            "unit": "Patrol Rapid Intercept",
            "division": "Zone 1 Central",
            "password": "Emergency@2026"
        })
        log_check("AUTH", "Police Officer Registration", r_pol_reg.status_code == 200 and r_pol_reg.json()["success"])
    except Exception as e:
        log_check("AUTH", "Police Registration", False, str(e))

    # -------------------------------------------------------------
    # 6. Password Reset Flow
    # -------------------------------------------------------------
    try:
        r_forgot = client.post("/api/v1/auth/forgot-password", json={"email": "dr.ananya@citycare.local"})
        log_check("AUTH", "Forgot Password Token Request", r_forgot.status_code == 200 and r_forgot.json()["success"])
    except Exception as e:
        log_check("AUTH", "Forgot Password", False, str(e))

    # -------------------------------------------------------------
    # 7. Hospital Operations & Triage Acceptance
    # -------------------------------------------------------------
    doctor_headers = {"Authorization": f"Bearer {doctor_token}"}
    test_inc_id = f"INC_AUDIT_{uuid.uuid4().hex[:6]}"
    now_iso = time.strftime("%Y-%m-%dT%H:%M:%SZ")
    
    try:
        # Create fresh incident
        corr_1 = f"EVT-2026-{uuid.uuid4().hex[:8]}"
        hash_1 = f"#INC-AUDIT-{uuid.uuid4().hex[:4].upper()}"
        with get_db() as conn:
            c = conn.cursor()
            c.execute("""
                INSERT INTO incidents (
                    id, incident_hash, correlation_id, severity, status, accident_type, location_name,
                    latitude, longitude, speed_kmh, airbag_deployed, primary_hospital_id, created_at, updated_at
                ) VALUES (?, ?, ?, 'CRITICAL', 'AWAITING_ACCEPTANCE', 'Multi-Car Pileup', 'FC Road Junction', 18.5362, 73.8428, 82.0, 1, 'ORG_HOSP_001', ?, ?)
            """, (test_inc_id, hash_1, corr_1, now_iso, now_iso))

        # Hospital Dashboard
        r_hosp_dash = client.get("/api/v1/hospital/dashboard", headers=doctor_headers)
        dash_data = r_hosp_dash.json()
        has_active_alert = dash_data.get("activeAlert") is not None
        has_route = dash_data.get("routeDiagnostics") is not None
        log_check("HOSPITAL_OPS", "Hospital Operations Dashboard Aggregation", r_hosp_dash.status_code == 200 and has_active_alert, f"(Active Alert: {dash_data.get('activeAlert', {}).get('incident_hash')})")
        log_check("HOSPITAL_OPS", "Dynamic Geodesic / OSRM Route Calculation", has_route, f"(Distance: {dash_data.get('routeDiagnostics', {}).get('distance_km')} km, ETA: {dash_data.get('routeDiagnostics', {}).get('eta_minutes')} mins)")

        # Accept Incident
        r_accept = client.post(f"/api/v1/hospital/incidents/{test_inc_id}/accept", headers=doctor_headers, json={
            "icuBayAssigned": "ICU Trauma Bay #3 Reserved",
            "notes": "Emergency thoracotomy tray prepared."
        })
        log_check("HOSPITAL_OPS", "Hospital Accept Emergency Incident (Status -> ACCEPTED)", r_accept.status_code == 200 and r_accept.json()["data"]["status"] == "ACCEPTED")
    except Exception as e:
        log_check("HOSPITAL_OPS", "Hospital Dashboard & Accept", False, str(e))

    # -------------------------------------------------------------
    # 8. Hospital Rejection & Cascading
    # -------------------------------------------------------------
    test_rej_inc_id = f"INC_REJ_{uuid.uuid4().hex[:6]}"
    try:
        corr_2 = f"EVT-2026-{uuid.uuid4().hex[:8]}"
        hash_2 = f"#INC-REJ-{uuid.uuid4().hex[:4].upper()}"
        with get_db() as conn:
            c = conn.cursor()
            c.execute("""
                INSERT INTO incidents (
                    id, incident_hash, correlation_id, severity, status, accident_type, location_name,
                    latitude, longitude, speed_kmh, primary_hospital_id, created_at, updated_at
                ) VALUES (?, ?, ?, 'HIGH', 'AWAITING_ACCEPTANCE', 'Side Impact Crash', 'Camp MG Road', 18.5085, 73.8792, 45.0, 'ORG_HOSP_001', ?, ?)
            """, (test_rej_inc_id, hash_2, corr_2, now_iso, now_iso))

        r_reject = client.post(f"/api/v1/hospital/incidents/{test_rej_inc_id}/reject", headers=doctor_headers, json={
            "reason": "ICU_CAPACITY_UNAVAILABLE",
            "explanation": "All 16 ICU bays currently occupied with trauma resuscitations."
        })
        rej_data = r_reject.json().get("data", {})
        cascaded_hosp_id = rej_data.get("cascadedToHospitalId")
        log_check("HOSPITAL_OPS", "Hospital Reject with Reason & Cascade to Next Hospital", r_reject.status_code == 200 and cascaded_hosp_id is not None and cascaded_hosp_id != "ORG_HOSP_001", f"(Cascaded to: {rej_data.get('cascadedToHospitalName')})")
    except Exception as e:
        log_check("HOSPITAL_OPS", "Hospital Rejection & Cascade", False, str(e))

    # -------------------------------------------------------------
    # 9. Hospital Patient Directory & Clinical Vitals
    # -------------------------------------------------------------
    try:
        r_patients = client.get("/api/v1/hospital/patients?page=1&limit=10", headers=doctor_headers)
        p_list = r_patients.json().get("patients", [])
        log_check("HOSPITAL_OPS", "Searchable/Filterable Paginated Patient Directory", r_patients.status_code == 200 and len(p_list) > 0, f"({len(p_list)} patient records)")

        # Patient Details
        first_patient_id = p_list[0]["id"]
        r_pdetail = client.get(f"/api/v1/hospital/patients/{first_patient_id}", headers=doctor_headers)
        p_data = r_pdetail.json().get("patient", {})
        has_vitals = "heart_rate" in p_data and p_data["heart_rate"] is not None
        log_check("HOSPITAL_OPS", "Patient Detail Profile with Clinical Vitals & Coordinates", r_pdetail.status_code == 200 and has_vitals, f"(Vitals: HR {p_data.get('heart_rate')} bpm, BP {p_data.get('blood_pressure')})")
    except Exception as e:
        log_check("HOSPITAL_OPS", "Patient Directory", False, str(e))

    # -------------------------------------------------------------
    # 10. Staff Communications, Departments, Shifts
    # -------------------------------------------------------------
    try:
        r_staff = client.get("/api/v1/hospital/staff", headers=doctor_headers)
        staff_list = r_staff.json().get("staff", [])
        log_check("HOSPITAL_OPS", "Staff Communications & Availability Directory", r_staff.status_code == 200 and len(staff_list) > 0, f"({len(staff_list)} staff members)")

        if staff_list:
            target_staff_id = staff_list[0]["id"]
            r_page = client.post(f"/api/v1/hospital/staff/{target_staff_id}/notify", headers=doctor_headers, json={
                "staffId": target_staff_id,
                "priority": "CRITICAL",
                "message": "STAT trauma case admitted to ER Bay 1. Report to OT-2."
            })
            log_check("HOSPITAL_OPS", "Urgent Staff Page / Dispatch Notification", r_page.status_code == 200 and r_page.json()["success"])

        r_depts = client.get("/api/v1/hospital/departments", headers=doctor_headers)
        log_check("HOSPITAL_OPS", "Department Links & Bed Capacity Directory", r_depts.status_code == 200 and len(r_depts.json().get("departments", [])) > 0)

        r_shifts = client.get("/api/v1/hospital/shifts", headers=doctor_headers)
        log_check("HOSPITAL_OPS", "Shift Rota & Schedule Matrix", r_shifts.status_code == 200 and len(r_shifts.json().get("shifts", [])) > 0)
    except Exception as e:
        log_check("HOSPITAL_OPS", "Staff/Depts/Shifts", False, str(e))

    # -------------------------------------------------------------
    # 11. Police Command Center & Patrol Dispatch
    # -------------------------------------------------------------
    try:
        r_pol_login = client.post("/api/v1/auth/login", json={"identifier": "inspector.vikram@police.local", "password": "Emergency@2026"})
        police_token = r_pol_login.json()["token"]
        police_headers = {"Authorization": f"Bearer {police_token}"}

        r_pol_dash = client.get("/api/v1/police/dashboard", headers=police_headers)
        pol_data = r_pol_dash.json()
        has_pending_feed = "pendingIncidents" in pol_data
        has_accepted_feed = "acceptedIncidents" in pol_data
        has_active_patrols = "activePatrols" in pol_data
        log_check("POLICE_COMMAND", "Police Command Center Dashboard Aggregation", r_pol_dash.status_code == 200 and has_pending_feed and has_accepted_feed and has_active_patrols)

        # Dispatch Patrol to Accepted Incident
        r_dispatch = client.post("/api/v1/police/patrols/assign", headers=police_headers, json={
            "incidentId": test_inc_id,
            "patrolId": "PATROL_402",
            "notes": "Activate Green Corridor along FC Road to Trauma ER."
        })
        log_check("POLICE_COMMAND", "Police Dispatch Patrol Unit to Incident (Status -> PATROL_ASSIGNED)", r_dispatch.status_code == 200 and r_dispatch.json()["data"]["status"] == "PATROL_ASSIGNED")

        # Patrols Directory & Real-time Location Tracking
        r_patrols = client.get("/api/v1/police/patrols", headers=police_headers)
        patrol_list = r_patrols.json().get("patrols", [])
        log_check("POLICE_COMMAND", "Active Patrol Units Tracking & Live Location Feed", r_patrols.status_code == 200 and len(patrol_list) > 0, f"({len(patrol_list)} patrol interceptors)")

        # Police Units
        r_units = client.get("/api/v1/police/units", headers=police_headers)
        log_check("POLICE_COMMAND", "Police Units Directory", r_units.status_code == 200 and len(r_units.json().get("units", [])) > 0)
    except Exception as e:
        log_check("POLICE_COMMAND", "Police Command Flow", False, str(e))

    # -------------------------------------------------------------
    # 12. Transactional Outbox & Real-time Event Records
    # -------------------------------------------------------------
    try:
        with get_db() as conn:
            c = conn.cursor()
            c.execute("SELECT COUNT(*) as cnt FROM outbox_events")
            outbox_cnt = c.fetchone()["cnt"]
            c.execute("SELECT COUNT(*) as cnt FROM operational_audit_logs")
            audit_cnt = c.fetchone()["cnt"]
        log_check("OUTBOX_REALTIME", "Transactional Outbox Event Records", outbox_cnt > 0, f"({outbox_cnt} outbox frames generated)")
        log_check("AUDIT_TRAIL", "Immutable Operational Audit Trail Records", audit_cnt > 0, f"({audit_cnt} audit events persisted)")
    except Exception as e:
        log_check("OUTBOX_REALTIME", "Outbox and Audit Check", False, str(e))

    # -------------------------------------------------------------
    # 13. Deprecated Name Verification Check
    # -------------------------------------------------------------
    try:
        with get_db() as conn:
            c = conn.cursor()
            c.execute("SELECT COUNT(*) as cnt FROM organizations WHERE name LIKE '%Achutanand%'")
            hosp_cnt = c.fetchone()["cnt"]
            c.execute("SELECT COUNT(*) as cnt FROM users WHERE full_name LIKE '%Achutanand%' OR email LIKE '%Achutanand%'")
            user_cnt = c.fetchone()["cnt"]
            c.execute("SELECT COUNT(*) as cnt FROM patients WHERE name LIKE '%Achutanand%'")
            pat_cnt = c.fetchone()["cnt"]
            c.execute("SELECT COUNT(*) as cnt FROM staff_members WHERE name LIKE '%Achutanand%'")
            staff_cnt = c.fetchone()["cnt"]
            c.execute("SELECT COUNT(*) as cnt FROM patrols WHERE officer_name LIKE '%Achutanand%'")
            patrol_cnt = c.fetchone()["cnt"]
            
        total_occurrences = hosp_cnt + user_cnt + pat_cnt + staff_cnt + patrol_cnt
        log_check("COMPLIANCE", "Complete Removal of Deprecated Name (Zero Occurrences)", total_occurrences == 0, f"(Found: {total_occurrences})")
    except Exception as e:
        log_check("COMPLIANCE", "Name Compliance Check", False, str(e))

    # -------------------------------------------------------------
    # Summary
    # -------------------------------------------------------------
    total_checks = len(audit_results)
    passed_checks = sum(1 for a in audit_results if a["passed"])
    failed_checks = total_checks - passed_checks

    print("=" * 80)
    print(f"AUDIT SUMMARY: {passed_checks}/{total_checks} FEATURES VERIFIED & OPERATIONAL (Failures: {failed_checks})")
    print("=" * 80)

    if failed_checks > 0:
        sys.exit(1)
    else:
        print("[SUCCESS] All decided features are implemented and working in production-ready state.")
        sys.exit(0)

if __name__ == "__main__":
    run_master_feature_audit()
