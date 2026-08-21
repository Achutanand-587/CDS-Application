"""
Automated Test Suite — Role-Based Access Control & Permission Boundaries
"""
import pytest
from app.auth.rbac import has_permission, require_permission
from fastapi import HTTPException

def test_hospital_admin_permissions():
    assert has_permission("HOSPITAL_ADMIN", "hospital:incident:accept") is True
    assert has_permission("HOSPITAL_ADMIN", "organization:user:approve") is True
    assert has_permission("HOSPITAL_ADMIN", "police:patrol:assign") is False

def test_doctor_clinical_permissions():
    assert has_permission("DOCTOR", "hospital:patient:view_clinical") is True
    assert has_permission("DOCTOR", "hospital:patient:update_vitals") is True
    assert has_permission("DOCTOR", "organization:user:approve") is False
    assert has_permission("DOCTOR", "police:patrol:manage") is False

def test_police_admin_permissions():
    assert has_permission("POLICE_ADMIN", "police:patrol:assign") is True
    assert has_permission("POLICE_ADMIN", "police:units:manage") is True
    assert has_permission("POLICE_ADMIN", "hospital:incident:accept") is False

def test_permission_enforcement_exception():
    # Should not raise for valid permission
    require_permission("POLICE_ADMIN", "police:patrol:assign")
    
    # Should raise HTTP 403 for unauthorized permission
    with pytest.raises(HTTPException) as exc_info:
        require_permission("POLICE_OFFICER", "hospital:incident:accept")
    assert exc_info.value.status_code == 403
