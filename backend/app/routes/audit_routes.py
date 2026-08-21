"""
Emergency Operations Platform — Operational Audit Logs API Route
"""
from typing import Optional
from fastapi import APIRouter, Depends, Query
from app.database import get_db
from app.auth.middleware import require_perm

router = APIRouter(prefix="/api/v1/audit", tags=["Audit Logs"])

@router.get("/logs")
def get_audit_logs(
    action: Optional[str] = None,
    correlation_id: Optional[str] = None,
    limit: int = Query(50, ge=1, le=200),
    current_user: dict = Depends(require_perm("audit:logs:view"))
):
    """Retrieves immutable operational audit trail entries."""
    with get_db() as conn:
        cursor = conn.cursor()
        query = "SELECT * FROM operational_audit_logs WHERE 1=1"
        params = []
        
        if action:
            query += " AND action = ?"
            params.append(action)
        if correlation_id:
            query += " AND correlation_id = ?"
            params.append(correlation_id)
            
        query += " ORDER BY created_at DESC LIMIT ?"
        params.append(limit)
        
        cursor.execute(query, params)
        logs = [dict(r) for r in cursor.fetchall()]
        return {"success": True, "logs": logs}
