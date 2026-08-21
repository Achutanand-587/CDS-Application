"""
Emergency Operations Platform — Authentication Middleware & Dependency Injection
"""
from fastapi import Request, HTTPException, status, Depends
from datetime import datetime, timezone
from typing import Optional, Dict, Any
from app.database import get_db
from app.auth.security import hash_token
from app.auth.rbac import require_permission

def get_current_user(request: Request) -> Dict[str, Any]:
    """
    Extracts session token from Authorization Header (Bearer) or Cookie (__Host-Session).
    Validates against the sessions table and checks that user is ACTIVE.
    """
    auth_header = request.headers.get("Authorization")
    token = None
    if auth_header and auth_header.startswith("Bearer "):
        token = auth_header.split(" ")[1]
    elif request.cookies.get("__Host-Session"):
        token = request.cookies.get("__Host-Session")
    
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "error": {
                    "code": "UNAUTHORIZED",
                    "message": "Authentication session required."
                }
            }
        )
    
    token_hash = hash_token(token)
    now_iso = datetime.now(timezone.utc).isoformat()
    
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT s.id as session_id, s.expires_at, s.revoked_at,
                   u.id, u.email, u.full_name, u.role, u.status, u.organization_id,
                   o.name as organization_name, o.type as organization_type
            FROM sessions s
            JOIN users u ON s.user_id = u.id
            JOIN organizations o ON u.organization_id = o.id
            WHERE s.session_token_hash = ?
        """, (token_hash,))
        row = cursor.fetchone()
        
        if not row:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail={"error": {"code": "SESSION_EXPIRED", "message": "Invalid or expired session. Please sign in again."}}
            )
        
        if row["revoked_at"] is not None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail={"error": {"code": "SESSION_REVOKED", "message": "This session has been revoked."}}
            )
        
        if row["expires_at"] < now_iso:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail={"error": {"code": "SESSION_EXPIRED", "message": "Your session has expired. Please sign in again."}}
            )
        
        if row["status"] != "ACTIVE":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={"error": {"code": "ACCOUNT_NOT_ACTIVE", "message": f"Account status is '{row['status']}'. Organization approval required."}}
            )
        
        # Update last_active_at
        cursor.execute("UPDATE sessions SET last_active_at = ? WHERE id = ?", (now_iso, row["session_id"]))
        
        return {
            "id": row["id"],
            "email": row["email"],
            "fullName": row["full_name"],
            "role": row["role"],
            "status": row["status"],
            "organizationId": row["organization_id"],
            "organizationName": row["organization_name"],
            "organizationType": row["organization_type"],
            "sessionId": row["session_id"]
        }

def require_perm(permission: str):
    """Dependency that ensures the authenticated user possesses the required permission."""
    def dependency(user: Dict[str, Any] = Depends(get_current_user)):
        require_permission(user["role"], permission)
        return user
    return dependency
