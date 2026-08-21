"""
Emergency Operations Platform — Police Command Center API Routes
"""
import uuid
import logging
from typing import Optional
from datetime import datetime, timezone
from fastapi import APIRouter, HTTPException, Depends, Query, status
from app.database import get_db
from app.auth.middleware import get_current_user, require_perm
from app.models import AssignPatrolRequest, UpdatePatrolStatusRequest
from app.services.state_machine import assign_police_patrol
from app.services.core_client import calculate_route

logger = logging.getLogger("emergency_ops.police_routes")
router = APIRouter(prefix="/api/v1/police", tags=["Police Command Center"])

@router.get("/dashboard")
def get_police_dashboard(current_user: dict = Depends(require_perm("police:dashboard:view"))):
    """Aggregated command center dashboard payload."""
    with get_db() as conn:
        cursor = conn.cursor()
        
        # 1. Pending Incidents (Crash detected, awaiting hospital acceptance)
        cursor.execute("""
            SELECT i.*, p.name as patient_name, p.condition as patient_condition
            FROM incidents i
            LEFT JOIN patients p ON i.id = p.incident_id
            WHERE i.status IN ('DETECTED', 'PROCESSING', 'HOSPITAL_NOTIFIED', 'AWAITING_ACCEPTANCE', 'CASCADE_PENDING')
            ORDER BY i.created_at DESC
        """)
        pending_incidents = [dict(r) for r in cursor.fetchall()]
        
        # 2. Accepted Incidents (Hospital accepted, ready for patrol tracking)
        cursor.execute("""
            SELECT i.*, o.name as accepted_hospital_name, o.contact_phone as hospital_contact,
                   p.name as patient_name, pt.unit_code as assigned_patrol_unit, pt.officer_name as assigned_officer
            FROM incidents i
            LEFT JOIN organizations o ON i.accepted_hospital_id = o.id
            LEFT JOIN patients p ON i.id = p.incident_id
            LEFT JOIN patrols pt ON i.assigned_patrol_id = pt.id
            WHERE i.status IN ('ACCEPTED', 'PATROL_ASSIGNED', 'PATIENT_IN_TRANSIT', 'ARRIVED_AT_HOSPITAL', 'TREATMENT')
            ORDER BY i.accepted_at DESC, i.created_at DESC
        """)
        accepted_incidents = [dict(r) for r in cursor.fetchall()]
        
        # 3. Active Patrols
        cursor.execute("SELECT * FROM patrols ORDER BY unit_code ASC")
        patrols = [dict(r) for r in cursor.fetchall()]
        
        # 4. Command Center Statistics
        cursor.execute("""
            SELECT 
                COUNT(*) as total_patrols,
                SUM(CASE WHEN status = 'AVAILABLE' THEN 1 ELSE 0 END) as available_patrols,
                SUM(CASE WHEN status = 'ASSIGNED' OR status = 'EN_ROUTE' OR status = 'ON_SCENE' THEN 1 ELSE 0 END) as active_dispatch_patrols
            FROM patrols
        """)
        patrol_stats = dict(cursor.fetchone())

    return {
        "success": True,
        "pendingIncidents": pending_incidents,
        "acceptedIncidents": accepted_incidents,
        "activePatrols": patrols,
        "patrolStats": patrol_stats
    }

@router.get("/incidents")
def list_police_incidents(
    status_filter: Optional[str] = Query(None, alias="status"),
    current_user: dict = Depends(require_perm("police:incident:view"))
):
    """Lists incidents for police command overview."""
    with get_db() as conn:
        cursor = conn.cursor()
        if status_filter:
            cursor.execute("""
                SELECT i.*, o.name as accepted_hospital_name, p.name as patient_name
                FROM incidents i
                LEFT JOIN organizations o ON i.accepted_hospital_id = o.id
                LEFT JOIN patients p ON i.id = p.incident_id
                WHERE i.status = ?
                ORDER BY i.created_at DESC
            """, (status_filter,))
        else:
            cursor.execute("""
                SELECT i.*, o.name as accepted_hospital_name, p.name as patient_name
                FROM incidents i
                LEFT JOIN organizations o ON i.accepted_hospital_id = o.id
                LEFT JOIN patients p ON i.id = p.incident_id
                ORDER BY i.created_at DESC
            """)
        incidents = [dict(r) for r in cursor.fetchall()]
        return {"success": True, "incidents": incidents}

@router.get("/incidents/{incident_id}")
def get_police_incident_detail(
    incident_id: str,
    current_user: dict = Depends(require_perm("police:incident:view"))
):
    """Detailed police view with Leaflet route to assigned patrol."""
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT i.*, o.name as accepted_hospital_name, o.contact_phone as hospital_contact,
                   o.latitude as hospital_lat, o.longitude as hospital_lon,
                   p.name as patient_name, pt.unit_code as patrol_unit_code, pt.officer_name as patrol_officer,
                   pt.contact_number as patrol_contact, pt.current_lat as patrol_lat, pt.current_lon as patrol_lon
            FROM incidents i
            LEFT JOIN organizations o ON i.accepted_hospital_id = o.id
            LEFT JOIN patients p ON i.id = p.incident_id
            LEFT JOIN patrols pt ON i.assigned_patrol_id = pt.id
            WHERE i.id = ? OR i.incident_hash = ?
        """, (incident_id, incident_id))
        row = cursor.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail={"error": {"code": "INCIDENT_NOT_FOUND", "message": "Incident not found."}})
            
        incident = dict(row)

    route_info = None
    if incident.get("patrol_lat") and incident.get("patrol_lon"):
        route_info = calculate_route(
            start_lat=incident["patrol_lat"],
            start_lon=incident["patrol_lon"],
            dest_lat=incident["latitude"],
            dest_lon=incident["longitude"]
        )

    return {
        "success": True,
        "incident": incident,
        "patrolRoute": route_info
    }

@router.get("/patrols")
def list_patrols(current_user: dict = Depends(require_perm("police:patrol:view"))):
    """Lists all police patrol units with current location & assignment."""
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT pt.*, i.incident_hash, i.location_name as incident_location, i.severity as incident_severity
            FROM patrols pt
            LEFT JOIN incidents i ON pt.current_incident_id = i.id
            ORDER BY pt.unit_code ASC
        """)
        patrols = [dict(r) for r in cursor.fetchall()]
        return {"success": True, "patrols": patrols}

@router.get("/patrols/{patrol_id}")
def get_patrol_detail(
    patrol_id: str,
    current_user: dict = Depends(require_perm("police:patrol:view"))
):
    """Retrieves single patrol detail with live Leaflet route geometry to active incident."""
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT pt.*, i.incident_hash, i.location_name as incident_location,
                   i.latitude as incident_lat, i.longitude as incident_lon, i.severity as incident_severity
            FROM patrols pt
            LEFT JOIN incidents i ON pt.current_incident_id = i.id
            WHERE pt.id = ? OR pt.unit_code = ?
        """, (patrol_id, patrol_id))
        row = cursor.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail={"error": {"code": "PATROL_NOT_FOUND", "message": "Patrol unit not found."}})
            
        patrol = dict(row)

    route = None
    if patrol.get("incident_lat") and patrol.get("incident_lon"):
        route = calculate_route(
            start_lat=patrol["current_lat"],
            start_lon=patrol["current_lon"],
            dest_lat=patrol["incident_lat"],
            dest_lon=patrol["incident_lon"]
        )

    return {"success": True, "patrol": patrol, "route": route}

@router.post("/patrols/assign")
def assign_patrol_to_incident(
    req: AssignPatrolRequest,
    current_user: dict = Depends(require_perm("police:patrol:assign"))
):
    """Assigns patrol to crash scene, advancing state machine."""
    result = assign_police_patrol(
        incident_id=req.incidentId,
        patrol_id=req.patrolId,
        actor_email=current_user["email"],
        actor_id=current_user["id"],
        notes=req.notes
    )
    return {"success": True, "message": "Patrol unit dispatched successfully.", "data": result}

@router.put("/patrols/{patrol_id}/status")
def update_patrol_status(
    patrol_id: str,
    req: UpdatePatrolStatusRequest,
    current_user: dict = Depends(require_perm("police:patrol:update_status"))
):
    """Updates patrol unit status and coordinates."""
    now_iso = datetime.now(timezone.utc).isoformat()
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT id FROM patrols WHERE id = ? OR unit_code = ?", (patrol_id, patrol_id))
        patrol = cursor.fetchone()
        if not patrol:
            raise HTTPException(status_code=404, detail={"error": {"code": "PATROL_NOT_FOUND", "message": "Patrol unit not found."}})
            
        cursor.execute("""
            UPDATE patrols
            SET status = ?,
                current_lat = COALESCE(?, current_lat),
                current_lon = COALESCE(?, current_lon),
                last_ping_at = ?
            WHERE id = ?
        """, (req.status, req.currentLat, req.currentLon, now_iso, patrol["id"]))

    return {"success": True, "message": f"Patrol status updated to {req.status}."}

@router.get("/units")
def list_police_units(current_user: dict = Depends(require_perm("police:units:view"))):
    """Police units directory."""
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM patrols ORDER BY unit_code ASC")
        units = [dict(r) for r in cursor.fetchall()]
        return {"success": True, "units": units}

@router.get("/notifications")
def get_police_notifications(current_user: dict = Depends(require_perm("police:dashboard:view"))):
    """Police command center notifications feed."""
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT * FROM notifications
            WHERE (recipient_role IN ('POLICE_OFFICER', 'POLICE_ADMIN', 'COMMAND_CENTER_HEAD', 'DISPATCH_OPERATOR')
                   OR organization_id = ?)
            ORDER BY created_at DESC
            LIMIT 25
        """, (current_user["organizationId"],))
        notifs = [dict(r) for r in cursor.fetchall()]
        return {"success": True, "notifications": notifs}
