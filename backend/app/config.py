"""
Emergency Operations Platform — Production Configuration Module
"""
import os
import secrets
from pydantic import BaseModel
from dotenv import load_dotenv

load_dotenv()

class Settings(BaseModel):
    # App Environment
    APP_ENV: str = os.getenv("APP_ENV", "development") # development | staging | production
    APP_NAME: str = "Emergency Operations Platform (Zenith Enterprise)"
    APP_PORT: int = int(os.getenv("PORT", "3000"))
    APP_HOST: str = os.getenv("HOST", "0.0.0.0")
    DEBUG: bool = os.getenv("DEBUG", "true").lower() == "true"
    
    # Operational Database (Production PostgreSQL, local fallback)
    DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///./emergency_operations.db")
    DB_POOL_SIZE: int = int(os.getenv("DB_POOL_SIZE", "10"))
    DB_MAX_OVERFLOW: int = int(os.getenv("DB_MAX_OVERFLOW", "20"))
    
    # Authentication & Session Security
    SESSION_SECRET: str = os.getenv("SESSION_SECRET", secrets.token_hex(32))
    SESSION_EXPIRATION_HOURS: int = int(os.getenv("SESSION_EXPIRATION_HOURS", "24"))
    SESSION_COOKIE_NAME: str = "__Host-Session"
    SESSION_COOKIE_SECURE: bool = os.getenv("SESSION_COOKIE_SECURE", "false").lower() == "true"
    
    # OTP Security Configuration
    OTP_EXPIRATION_MINUTES: int = int(os.getenv("OTP_EXPIRATION_MINUTES", "10"))
    OTP_MAX_ATTEMPTS: int = int(os.getenv("OTP_MAX_ATTEMPTS", "5"))
    OTP_RESEND_COOLDOWN_SECONDS: int = int(os.getenv("OTP_RESEND_COOLDOWN_SECONDS", "60"))
    
    # Transactional Email (SMTP)
    EMAIL_PROVIDER: str = os.getenv("EMAIL_PROVIDER", "smtp") # smtp | test_logger
    SMTP_HOST: str = os.getenv("SMTP_HOST", "")
    SMTP_PORT: int = int(os.getenv("SMTP_PORT", "587"))
    SMTP_USER: str = os.getenv("SMTP_USER", "")
    SMTP_PASSWORD: str = os.getenv("SMTP_PASSWORD", "")
    SMTP_USE_TLS: bool = os.getenv("SMTP_USE_TLS", "true").lower() == "true"
    EMAIL_FROM: str = os.getenv("EMAIL_FROM", "emergency-ops@zenith.local")
    
    # Core Emergency Backend Integration
    CORE_API_BASE_URL: str = os.getenv("CORE_API_BASE_URL", "http://localhost:4000")
    CORE_ML_BASE_URL: str = os.getenv("CORE_ML_BASE_URL", "http://localhost:8000")
    CORE_SERVICE_CLIENT_ID: str = os.getenv("CORE_SERVICE_CLIENT_ID", "emergency-ops-service")
    CORE_SERVICE_CLIENT_SECRET: str = os.getenv("CORE_SERVICE_CLIENT_SECRET", "ops_service_hmac_secret_key_2026")
    
    # Simulation & Test Isolation
    DEMO_MODE: bool = os.getenv("DEMO_MODE", "true").lower() == "true"
    ENABLE_SIMULATION_ENDPOINT: bool = os.getenv("ENABLE_SIMULATION_ENDPOINT", "true").lower() == "true"
    
    # Routing Engine Configuration (Server-Side Proxy)
    OSRM_URL: str = os.getenv("OSRM_URL", "http://localhost:5000")
    GOOGLE_MAPS_SERVER_API_KEY: str = os.getenv("GOOGLE_MAPS_SERVER_API_KEY", "")

settings = Settings()
