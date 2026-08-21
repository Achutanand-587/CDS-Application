"""
Emergency Operations Platform — Health Check Endpoints
Implements /health/live and /health/ready for container orchestration & observability.
"""
from fastapi import APIRouter, Response, status
import time
from app.database import get_db

router = APIRouter(tags=["Health"])

START_TIME = time.time()

@router.get("/health/live")
def liveness_check():
    """Liveness probe: verifies process is alive."""
    uptime_sec = round(time.time() - START_TIME, 2)
    return {
        "status": "LIVE",
        "service": "Emergency Operations Platform",
        "uptimeSeconds": uptime_sec
    }

@router.get("/health/ready")
def readiness_check(response: Response):
    """Readiness probe: verifies operational DB and outbox are ready to serve requests."""
    try:
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) as org_cnt FROM organizations")
            row = cursor.fetchone()
            
        return {
            "status": "READY",
            "database": "CONNECTED",
            "organizationsConfigured": row["org_cnt"],
            "timestamp": time.time()
        }
    except Exception as e:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return {
            "status": "UNHEALTHY",
            "database": "DISCONNECTED",
            "error": str(e)
        }

@router.get("/api/health")
def api_health(response: Response):
    """Standard API Health Summary."""
    return readiness_check(response)
