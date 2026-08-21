"""
Emergency Operations Platform — Main Application Entrypoint
Unified FastAPI Backend powering Hospital Operations & Police Command Center.
"""
import time
import os
import asyncio
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.config import settings
from app.database import init_db
from app.seed import seed_database
from app.services.outbox_worker import run_outbox_processor
from app.routes.health import router as health_router
from app.routes.auth_routes import router as auth_router
from app.routes.org_routes import router as org_router
from app.routes.hospital_routes import router as hospital_router
from app.routes.police_routes import router as police_router
from app.routes.event_routes import router as event_router
from app.routes.audit_routes import router as audit_router
from app.routes.internal_routes import router as internal_router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("emergency_ops.main")

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup & background worker initialization."""
    init_db()
    seed_database()
    
    worker_task = None
    if os.environ.get("PYTEST_RUNNING") != "1":
        worker_task = asyncio.create_task(run_outbox_processor())
    
    yield
    
    if worker_task:
        worker_task.cancel()

app = FastAPI(
    title="Project Zenith — Emergency Operations Platform",
    description="Unified Hospital Triage & Police Command Operations Backend",
    version="1.0.0-PROD",
    lifespan=lifespan
)

# CORS Configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Security Headers & Request Correlation Middleware
@app.middleware("http")
async def security_and_timing_middleware(request: Request, call_next):
    start_time = time.time()
    response = await call_next(request)
    duration_ms = round((time.time() - start_time) * 1000, 2)
    
    # Security Headers
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["X-Response-Time-Ms"] = str(duration_ms)
    
    return response

# Standard Error Exception Handlers
@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    detail = exc.detail
    if isinstance(detail, dict) and "error" in detail:
        return JSONResponse(status_code=exc.status_code, content=detail)
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": {"code": "HTTP_ERROR", "message": str(detail)}}
    )

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    errors = exc.errors()
    first_err = errors[0] if errors else {}
    msg = f"{first_err.get('loc', ['field'])[-1]}: {first_err.get('msg', 'Validation error')}"
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={"error": {"code": "VALIDATION_ERROR", "message": msg, "details": errors}}
    )

@app.exception_handler(Exception)
async def generic_exception_handler(request: Request, exc: Exception):
    logger.error(f"[SERVER_ERROR] Unhandled exception on {request.method} {request.url.path}: {str(exc)}", exc_info=True)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"error": {"code": "INTERNAL_SERVER_ERROR", "message": "An unexpected error occurred during request processing."}}
    )

# Register API Routers
app.include_router(health_router)
app.include_router(auth_router)
app.include_router(org_router)
app.include_router(hospital_router)
app.include_router(police_router)
app.include_router(event_router)
app.include_router(audit_router)
app.include_router(internal_router)

# Mount Static Dashboard Files
dashboard_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "cds-emergency-system", "dashboard"))
web_preview_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "web_preview"))

if os.path.exists(dashboard_dir):
    app.mount("/preview", StaticFiles(directory=dashboard_dir, html=True), name="preview")
    app.mount("/", StaticFiles(directory=dashboard_dir, html=True), name="static")
