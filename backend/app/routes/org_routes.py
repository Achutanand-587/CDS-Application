"""
Emergency Operations Platform — Organization & Member Management Routes
"""
import logging
from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, HTTPException, Depends, status
from app.database import get_db
from app.auth.middleware import get_current_user, require_perm
from app.models import OrganizationMemberActionRequest
from app.services.audit_service import log_audit_event

logger = logging.getLogger("emergency_ops.org_routes")
router = APIRouter(prefix="/api/v1/organization", tags=["Organization Management"])

@router.get("/list")
def list_organizations(type: Optional[str] = None):
    """Public listing of active verified organizations for registration selection."""
    with get_db() as conn:
        cursor = conn.cursor()
        if type:
            cursor.execute("SELECT id, type, name, reg_code, department, contact_phone, latitude, longitude FROM organizations WHERE type = ? AND is_active = 1", (type.upper(),))
        else:
            cursor.execute("SELECT id, type, name, reg_code, department, contact_phone, latitude, longitude FROM organizations WHERE is_active = 1")
            
        orgs = [dict(row) for row in cursor.fetchall()]
        return {"success": True, "organizations": orgs}

@router.get("/members/pending")
def get_pending_members(current_user: dict = Depends(require_perm("organization:user:approve"))):
    """Organization Admin view: lists users awaiting approval for this organization."""
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT u.id, u.email, u.full_name, u.mobile, u.role, u.status, u.created_at,
                   hp.emergency_dept, hp.medical_designation, hp.staff_id,
                   pp.employee_id, pp.rank, pp.unit
            FROM users u
            LEFT JOIN hospital_profiles hp ON u.id = hp.user_id
            LEFT JOIN police_profiles pp ON u.id = pp.user_id
            WHERE u.organization_id = ? AND u.status = 'PENDING_ORGANIZATION_APPROVAL'
            ORDER BY u.created_at ASC
        """, (current_user["organizationId"],))
        members = [dict(row) for row in cursor.fetchall()]
        return {"success": True, "pendingMembers": members}

@router.post("/members/{user_id}/action")
def update_member_status(
    user_id: str,
    req: OrganizationMemberActionRequest,
    current_user: dict = Depends(require_perm("organization:user:approve"))
):
    """Approves, rejects, or suspends an organization member."""
    now_iso = datetime.now(timezone.utc).isoformat()
    status_map = {
        "APPROVE": "ACTIVE",
        "REJECT": "REJECTED",
        "SUSPEND": "SUSPENDED"
    }
    new_status = status_map[req.action]
    
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT id, email, organization_id FROM users WHERE id = ?", (user_id,))
        user = cursor.fetchone()
        
        if not user:
            raise HTTPException(status_code=404, detail={"error": {"code": "USER_NOT_FOUND", "message": "Member not found."}})
            
        if user["organization_id"] != current_user["organizationId"]:
            raise HTTPException(status_code=403, detail={"error": {"code": "FORBIDDEN", "message": "Cannot manage members outside your organization."}})
            
        cursor.execute("UPDATE users SET status = ?, updated_at = ? WHERE id = ?", (new_status, now_iso, user_id))
        
        # If suspended/rejected, revoke active sessions
        if new_status in ("REJECTED", "SUSPENDED"):
            cursor.execute("UPDATE sessions SET revoked_at = ? WHERE user_id = ?", (now_iso, user_id))
            
        log_audit_event(
            action=f"MEMBER_{req.action}",
            entity="USER",
            entity_id=user_id,
            actor_email=current_user["email"],
            actor_id=current_user["id"],
            metadata={"newStatus": new_status, "reason": req.reason},
            conn=conn
        )

    return {"success": True, "message": f"User status updated to {new_status}.", "status": new_status}
