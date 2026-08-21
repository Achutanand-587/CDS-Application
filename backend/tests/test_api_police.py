"""
Automated Test Suite — Police Command Center REST API Endpoints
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

def get_police_auth_token():
    resp = client.post("/api/v1/auth/login", json={
        "identifier": "inspector.vikram@police.local",
        "password": "Emergency@2026"
    })
    assert resp.status_code == 200
    return resp.json()["token"]

def test_police_dashboard_api():
    token = get_police_auth_token()
    headers = {"Authorization": f"Bearer {token}"}
    
    resp = client.get("/api/v1/police/dashboard", headers=headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is True
    assert "pendingIncidents" in data
    assert "acceptedIncidents" in data
    assert "activePatrols" in data

def test_police_patrols_api():
    token = get_police_auth_token()
    headers = {"Authorization": f"Bearer {token}"}
    
    r_patrols = client.get("/api/v1/police/patrols", headers=headers)
    assert r_patrols.status_code == 200
    data = r_patrols.json()
    assert data["success"] is True
    assert len(data["patrols"]) > 0

def test_police_units_api():
    token = get_police_auth_token()
    headers = {"Authorization": f"Bearer {token}"}
    
    r_units = client.get("/api/v1/police/units", headers=headers)
    assert r_units.status_code == 200
    assert len(r_units.json()["units"]) > 0
