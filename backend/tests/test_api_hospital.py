"""
Automated Test Suite — Hospital REST API Endpoints
"""
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.database import init_db
from app.seed import seed_database

client = TestClient(app)

@pytest.fixture(autouse=True)
def setup_db():
    init_db()
    seed_database()

def get_hospital_auth_token():
    resp = client.post("/api/v1/auth/login", json={
        "identifier": "dr.ananya@citycare.local",
        "password": "Emergency@2026"
    })
    assert resp.status_code == 200
    return resp.json()["token"]

def test_health_endpoints():
    r_live = client.get("/health/live")
    assert r_live.status_code == 200
    assert r_live.json()["status"] == "LIVE"
    
    r_ready = client.get("/health/ready")
    assert r_ready.status_code == 200
    assert r_ready.json()["status"] == "READY"

def test_hospital_dashboard_api():
    token = get_hospital_auth_token()
    headers = {"Authorization": f"Bearer {token}"}
    
    resp = client.get("/api/v1/hospital/dashboard", headers=headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is True
    assert "hospital" in data
    assert "departments" in data
    assert "staffStats" in data

def test_hospital_patient_directory_api():
    token = get_hospital_auth_token()
    headers = {"Authorization": f"Bearer {token}"}
    
    resp = client.get("/api/v1/hospital/patients?page=1&limit=10", headers=headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is True
    assert len(data["patients"]) > 0

def test_hospital_staff_and_departments_api():
    token = get_hospital_auth_token()
    headers = {"Authorization": f"Bearer {token}"}
    
    r_staff = client.get("/api/v1/hospital/staff", headers=headers)
    assert r_staff.status_code == 200
    assert len(r_staff.json()["staff"]) > 0
    
    r_depts = client.get("/api/v1/hospital/departments", headers=headers)
    assert r_depts.status_code == 200
    assert len(r_depts.json()["departments"]) > 0
