"""
Emergency Operations Platform — Role-Based Access Control (RBAC) & Permissions Matrix
"""
from typing import Set, Dict, List
from fastapi import HTTPException, status

ROLE_PERMISSIONS: Dict[str, Set[str]] = {
    "HOSPITAL_ADMIN": {
        "hospital:dashboard:view",
        "hospital:incident:view",
        "hospital:incident:accept",
        "hospital:incident:reject",
        "hospital:patient:view_operational",
        "hospital:patient:view_clinical",
        "hospital:patient:update_operational",
        "hospital:staff:view",
        "hospital:staff:manage",
        "hospital:departments:view",
        "hospital:departments:manage",
        "hospital:shifts:view",
        "hospital:shifts:manage",
        "organization:user:approve",
        "organization:user:reject",
        "organization:user:suspend",
        "audit:logs:view"
    },
    "HOSPITAL_STAFF": {
        "hospital:dashboard:view",
        "hospital:incident:view",
        "hospital:incident:accept",
        "hospital:incident:reject",
        "hospital:patient:view_operational",
        "hospital:patient:update_operational",
        "hospital:staff:view",
        "hospital:departments:view",
        "hospital:shifts:view"
    },
    "DOCTOR": {
        "hospital:dashboard:view",
        "hospital:incident:view",
        "hospital:incident:accept",
        "hospital:incident:reject",
        "hospital:patient:view_operational",
        "hospital:patient:view_clinical",
        "hospital:patient:update_clinical",
        "hospital:patient:update_operational",
        "hospital:patient:update_vitals",
        "hospital:staff:view",
        "hospital:departments:view",
        "hospital:shifts:view"
    },
    "POLICE_ADMIN": {
        "police:dashboard:view",
        "police:incident:view",
        "police:patrol:view",
        "police:patrol:assign",
        "police:patrol:manage",
        "police:units:view",
        "police:units:manage",
        "organization:user:approve",
        "organization:user:reject",
        "organization:user:suspend",
        "audit:logs:view"
    },
    "COMMAND_CENTER_HEAD": {
        "police:dashboard:view",
        "police:incident:view",
        "police:patrol:view",
        "police:patrol:assign",
        "police:patrol:override",
        "police:units:view",
        "audit:logs:view"
    },
    "POLICE_OFFICER": {
        "police:dashboard:view",
        "police:incident:view_emergency_only",
        "police:patrol:view_self",
        "police:patrol:update_status"
    },
    "DISPATCH_OPERATOR": {
        "police:dashboard:view",
        "police:incident:view",
        "police:patrol:view",
        "police:patrol:assign"
    }
}

def has_permission(role: str, permission: str) -> bool:
    """Checks if a given role has the specified permission."""
    perms = ROLE_PERMISSIONS.get(role, set())
    return permission in perms

def require_permission(role: str, permission: str):
    """Raises HTTP 403 Forbidden if the role lacks the required permission."""
    if not has_permission(role, permission):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "error": {
                    "code": "FORBIDDEN",
                    "message": f"User with role '{role}' lacks required permission: '{permission}'"
                }
            }
        )
