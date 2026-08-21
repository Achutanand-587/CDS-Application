"""
Emergency Operations Platform — Hospital Operations API Routes
"""
import uuid
import json
import logging
from typing import Optional
from datetime import datetime, timezone
from fastapi import APIRouter, HTTPException, Depends, Query, status
from app.database import get_db
from app.auth.middleware import get_current_user, require_perm
from app.models import (
    HospitalAcceptRequest, HospitalRejectRequest,
    UpdatePatientStatusRequest, NotifyStaffRequest
)
from app.services.state_machine import accept_incident, reject_and_cascade_incident
from app.services.core_client import calculate_route

logger = logging.getLogger("emergency_ops.hospital_routes")
router = APIRouter(prefix="/api/v1/hospital", tags=["Hospital Operations"])

@router.get("/dashboard")
def get_hospital_dashboard(current_user: dict = Depends(require_perm("hospital:dashboard:view"))):
    """Aggregated dashboard payload for hospital triage and operations shell."""
    hospital_id = current_user["organizationId"]
    
    with get_db() as conn:
        cursor = conn.cursor()
        
        # 1. Fetch Hospital Details & Coordinates
        cursor.execute("SELECT * FROM organizations WHERE id = ?", (hospital_id,))
        hosp = dict(cursor.fetchone())
        
        # 2. Active Emergency Alert (Latest incident awaiting acceptance or primary for this hospital)
        cursor.execute("""
            SELECT i.*, p.name as patient_name, p.age as patient_age, p.blood_group as patient_blood_group,
                   p.condition as patient_condition
            FROM incidents i
            LEFT JOIN patients p ON i.id = p.incident_id
            WHERE (i.primary_hospital_id = ? OR i.accepted_hospital_id = ?)
              AND i.status IN ('HOSPITAL_NOTIFIED', 'AWAITING_ACCEPTANCE', 'ACCEPTED', 'PATROL_ASSIGNED', 'PATIENT_IN_TRANSIT')
            ORDER BY i.created_at DESC
            LIMIT 1
        """, (hospital_id, hospital_id))
        alert_row = cursor.fetchone()
        active_alert = dict(alert_row) if alert_row else None
        
        # 3. Accepted Patients List
        cursor.execute("""
            SELECT p.*, i.incident_hash, i.severity as incident_severity
            FROM patients p
            JOIN incidents i ON p.incident_id = i.id
            WHERE i.accepted_hospital_id = ? AND i.status != 'RESOLVED'
            ORDER BY p.updated_at DESC
            LIMIT 10
        """, (hospital_id,))
        accepted_patients = [dict(r) for r in cursor.fetchall()]
        
        # 4. Department Capacities
        cursor.execute("SELECT * FROM departments WHERE hospital_id = ?", (hospital_id,))
        departments = [dict(r) for r in cursor.fetchall()]
        
        # 5. Staff Availability Count
        cursor.execute("""
            SELECT 
                COUNT(*) as total_staff,
                SUM(CASE WHEN availability = 'AVAILABLE' THEN 1 ELSE 0 END) as available_staff,
                SUM(CASE WHEN availability = 'ON_DUTY' THEN 1 ELSE 0 END) as on_duty_staff,
                SUM(CASE WHEN availability = 'IN_SURGERY' THEN 1 ELSE 0 END) as in_surgery_staff
            FROM staff_members
            WHERE hospital_id = ?
        """, (hospital_id,))
        staff_stats = dict(cursor.fetchone())
        
        # 6. Today's Shifts
        cursor.execute("""
            SELECT * FROM shifts
            WHERE hospital_id = ?
            ORDER BY start_time ASC
            LIMIT 5
        """, (hospital_id,))
        recent_shifts = [dict(r) for r in cursor.fetchall()]

    # Route calculation for active alert if present
    route_diagnostics = None
    if active_alert:
        route_diagnostics = calculate_route(
            start_lat=active_alert["latitude"],
            start_lon=active_alert["longitude"],
            dest_lat=hosp["latitude"],
            dest_lon=hosp["longitude"]
        )

    return {
        "success": True,
        "hospital": hosp,
        "activeAlert": active_alert,
        "routeDiagnostics": route_diagnostics,
        "acceptedPatients": accepted_patients,
        "departments": departments,
        "staffStats": staff_stats,
        "recentShifts": recent_shifts
    }

@router.get("/incidents")
def list_hospital_incidents(
    status_filter: Optional[str] = Query(None, alias="status"),
    current_user: dict = Depends(require_perm("hospital:incident:view"))
):
    """Lists incidents relevant to this hospital."""
    hospital_id = current_user["organizationId"]
    with get_db() as conn:
        cursor = conn.cursor()
        if status_filter:
            cursor.execute("""
                SELECT i.*, p.name as patient_name, p.condition as patient_condition
                FROM incidents i
                LEFT JOIN patients p ON i.id = p.incident_id
                WHERE (i.primary_hospital_id = ? OR i.accepted_hospital_id = ?)
                  AND i.status = ?
                ORDER BY i.created_at DESC
            """, (hospital_id, hospital_id, status_filter))
        else:
            cursor.execute("""
                SELECT i.*, p.name as patient_name, p.condition as patient_condition
                FROM incidents i
                LEFT JOIN patients p ON i.id = p.incident_id
                WHERE (i.primary_hospital_id = ? OR i.accepted_hospital_id = ?)
                ORDER BY i.created_at DESC
            """, (hospital_id, hospital_id))
        incidents = [dict(r) for r in cursor.fetchall()]
        return {"success": True, "incidents": incidents}

@router.get("/incidents/{incident_id}")
def get_hospital_incident_detail(
    incident_id: str,
    current_user: dict = Depends(require_perm("hospital:incident:view"))
):
    """Retrieves full incident details, patient telemetry, and route calculation."""
    hospital_id = current_user["organizationId"]
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM organizations WHERE id = ?", (hospital_id,))
        hosp = dict(cursor.fetchone())
        
        cursor.execute("""
            SELECT i.*, p.id as patient_id, p.name as patient_name, p.age as patient_age,
                   p.blood_group as patient_blood_group, p.diagnosis as patient_diagnosis,
                   p.condition as patient_condition, p.treatment_status as patient_treatment_status
            FROM incidents i
            LEFT JOIN patients p ON i.id = p.incident_id
            WHERE i.id = ? OR i.incident_hash = ?
        """, (incident_id, incident_id))
        row = cursor.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail={"error": {"code": "INCIDENT_NOT_FOUND", "message": "Incident not found."}})
            
        incident = dict(row)
        
        # Fetch Rejection History if any
        cursor.execute("SELECT * FROM hospital_rejections WHERE incident_id = ? ORDER BY created_at ASC", (incident["id"],))
        rejections = [dict(r) for r in cursor.fetchall()]

    route_info = calculate_route(
        start_lat=incident["latitude"],
        start_lon=incident["longitude"],
        dest_lat=hosp["latitude"],
        dest_lon=hosp["longitude"]
    )

    return {
        "success": True,
        "incident": incident,
        "rejectionHistory": rejections,
        "route": route_info
    }

@router.post("/incidents/{incident_id}/accept")
def accept_emergency_incident(
    incident_id: str,
    req: HospitalAcceptRequest,
    current_user: dict = Depends(require_perm("hospital:incident:accept"))
):
    """Executes state transition to ACCEPTED, assigns ICU bed, and notifies Police."""
    result = accept_incident(
        incident_id=incident_id,
        hospital_id=current_user["organizationId"],
        actor_email=current_user["email"],
        actor_id=current_user["id"],
        icu_bay_assigned=req.icuBayAssigned,
        notes=req.notes
    )
    return {"success": True, "message": "Emergency Incident Accepted successfully.", "data": result}

@router.post("/incidents/{incident_id}/reject")
def reject_emergency_incident(
    incident_id: str,
    req: HospitalRejectRequest,
    current_user: dict = Depends(require_perm("hospital:incident:reject"))
):
    """Executes state transition to REJECTED with structured reason and cascades to next hospital."""
    result = reject_and_cascade_incident(
        incident_id=incident_id,
        hospital_id=current_user["organizationId"],
        reason=req.reason,
        actor_email=current_user["email"],
        actor_id=current_user["id"],
        explanation=req.explanation
    )
    return {"success": True, "message": "Incident rejected and cascaded to next hospital.", "data": result}

@router.get("/patients")
def get_patient_directory(
    search: Optional[str] = None,
    department: Optional[str] = None,
    status_filter: Optional[str] = Query(None, alias="status"),
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=50),
    current_user: dict = Depends(require_perm("hospital:patient:view_operational"))
):
    """Paginated, searchable, sortable patient matrix with role-based field filtering."""
    offset = (page - 1) * limit
    is_doctor = current_user["role"] == "DOCTOR"
    
    with get_db() as conn:
        cursor = conn.cursor()
        query = "SELECT * FROM patients WHERE 1=1"
        params = []
        
        if search:
            query += " AND (name LIKE ? OR patient_code LIKE ? OR diagnosis LIKE ?)"
            s_param = f"%{search}%"
            params.extend([s_param, s_param, s_param])
            
        if department:
            query += " AND department = ?"
            params.append(department)
            
        if status_filter:
            query += " AND condition = ?"
            params.append(status_filter)
            
        # Count total
        count_query = f"SELECT COUNT(*) as total FROM ({query})"
        cursor.execute(count_query, params)
        total_records = cursor.fetchone()["total"]
        
        # Paginated items
        query += " ORDER BY created_at DESC LIMIT ? OFFSET ?"
        params.extend([limit, offset])
        cursor.execute(query, params)
        rows = [dict(r) for r in cursor.fetchall()]
        
        # Filter medical fields if not clinical role
        for p in rows:
            if not is_doctor:
                p["heart_rate"] = "Available to Clinical Doctor only"
                p["blood_pressure"] = "Available to Clinical Doctor only"
                p["spo2"] = "Available to Clinical Doctor only"

    return {
        "success": True,
        "page": page,
        "limit": limit,
        "total": total_records,
        "totalPages": (total_records + limit - 1) // limit,
        "patients": rows
    }

@router.get("/patients/{patient_id}")
def get_patient_details(
    patient_id: str,
    current_user: dict = Depends(require_perm("hospital:patient:view_operational"))
):
    """Returns single patient record with emergency incident telemetry and Leaflet coordinates."""
    is_doctor = current_user["role"] == "DOCTOR"
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT p.*, i.incident_hash, i.severity as incident_severity,
                   i.accident_type, i.location_name, i.latitude as incident_lat, i.longitude as incident_lon,
                   i.speed_kmh, i.airbag_deployed, i.status as incident_status
            FROM patients p
            LEFT JOIN incidents i ON p.incident_id = i.id
            WHERE p.id = ? OR p.patient_code = ?
        """, (patient_id, patient_id))
        row = cursor.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail={"error": {"code": "PATIENT_NOT_FOUND", "message": "Patient record not found."}})
            
        patient = dict(row)
        if not is_doctor:
            patient["heart_rate"] = "Clinical role required"
            patient["blood_pressure"] = "Clinical role required"
            patient["spo2"] = "Clinical role required"

    return {"success": True, "patient": patient}

@router.put("/patients/{patient_id}/status")
def update_patient_status(
    patient_id: str,
    req: UpdatePatientStatusRequest,
    current_user: dict = Depends(require_perm("hospital:patient:update_operational"))
):
    """Updates patient condition and treatment status."""
    now_iso = datetime.now(timezone.utc).isoformat()
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT id, name FROM patients WHERE id = ? OR patient_code = ?", (patient_id, patient_id))
        p = cursor.fetchone()
        if not p:
            raise HTTPException(status_code=404, detail={"error": {"code": "PATIENT_NOT_FOUND", "message": "Patient not found."}})
            
        cursor.execute("""
            UPDATE patients
            SET condition = COALESCE(?, condition),
                treatment_status = COALESCE(?, treatment_status),
                admission_status = COALESCE(?, admission_status),
                department = COALESCE(?, department),
                responsible_doctor = COALESCE(?, responsible_doctor),
                updated_at = ?
            WHERE id = ?
        """, (req.condition, req.treatmentStatus, req.admissionStatus, req.department, req.responsibleDoctor, now_iso, p["id"]))

    return {"success": True, "message": "Patient status updated successfully."}

@router.get("/staff")
def list_hospital_staff(current_user: dict = Depends(require_perm("hospital:staff:view"))):
    """Staff availability directory."""
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM staff_members WHERE hospital_id = ? ORDER BY name ASC", (current_user["organizationId"],))
        staff = [dict(r) for r in cursor.fetchall()]
        return {"success": True, "staff": staff}

@router.post("/staff/{staff_id}/notify")
def notify_staff_member(
    staff_id: str,
    req: NotifyStaffRequest,
    current_user: dict = Depends(require_perm("hospital:staff:view"))
):
    """Sends urgent internal dispatch notification to on-duty staff."""
    now_iso = datetime.now(timezone.utc).isoformat()
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM staff_members WHERE id = ?", (staff_id,))
        s = cursor.fetchone()
        if not s:
            raise HTTPException(status_code=404, detail={"error": {"code": "STAFF_NOT_FOUND", "message": "Staff member not found."}})
            
        cursor.execute("""
            INSERT INTO notifications (id, recipient_role, organization_id, event_type, title, message, entity_ref, created_at)
            VALUES (?, 'DOCTOR', ?, 'STAFF_PAGE', ?, ?, ?, ?)
        """, (str(uuid.uuid4()), current_user["organizationId"], f"Urgent Notice: {s['name']}", req.message, staff_id, now_iso))

    return {"success": True, "message": f"Notification dispatched to {s['name']}."}

@router.get("/departments")
def list_hospital_departments(current_user: dict = Depends(require_perm("hospital:departments:view"))):
    """Department links and bed capacity."""
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM departments WHERE hospital_id = ?", (current_user["organizationId"],))
        depts = [dict(r) for r in cursor.fetchall()]
        return {"success": True, "departments": depts}

@router.get("/shifts")
def list_hospital_shifts(current_user: dict = Depends(require_perm("hospital:shifts:view"))):
    """Shift schedule matrix."""
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM shifts WHERE hospital_id = ? ORDER BY shift_date DESC, start_time ASC", (current_user["organizationId"],))
        shifts = [dict(r) for r in cursor.fetchall()]
        return {"success": True, "shifts": shifts}

@router.get("/notifications")
def get_hospital_notifications(current_user: dict = Depends(require_perm("hospital:dashboard:view"))):
    """Notifications feed."""
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT * FROM notifications
            WHERE (organization_id = ? OR organization_id IS NULL)
            ORDER BY created_at DESC
            LIMIT 25
        """, (current_user["organizationId"],))
        notifs = [dict(r) for r in cursor.fetchall()]
        return {"success": True, "notifications": notifs}

@router.post("/notifications/mark-read")
def mark_notifications_read(current_user: dict = Depends(require_perm("hospital:dashboard:view"))):
    """Marks all notifications as read."""
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("UPDATE notifications SET is_read = 1 WHERE organization_id = ? OR organization_id IS NULL", (current_user["organizationId"],))
    return {"success": True, "message": "All notifications marked as read."}
