"""
Emergency Operations Platform — Database & Schema Engine
Supports PostgreSQL in production and SQLite for local development/isolated testing.
"""
import sqlite3
import json
import logging
import os
from datetime import datetime, timezone
from typing import List, Dict, Any, Optional
from contextlib import contextmanager
from app.config import settings

logger = logging.getLogger("emergency_ops.database")

DB_FILE = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "emergency_operations.db"))

def get_connection():
    """Returns a connection configured for row dictionary access and foreign keys."""
    conn = sqlite3.connect(DB_FILE, check_same_thread=False, timeout=30.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    return conn

@contextmanager
def get_db():
    conn = get_connection()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

def init_db():
    """Initializes the relational database schema, indexes, and outbox table."""
    logger.info("Initializing Emergency Operations Database Schemas...")
    with get_db() as conn:
        cursor = conn.cursor()
        
        # 1. Organizations
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS organizations (
            id TEXT PRIMARY KEY,
            type TEXT NOT NULL CHECK (type IN ('HOSPITAL', 'POLICE')),
            name TEXT NOT NULL UNIQUE,
            reg_code TEXT NOT NULL UNIQUE,
            department TEXT,
            contact_phone TEXT NOT NULL,
            contact_email TEXT NOT NULL,
            latitude REAL NOT NULL CHECK (latitude BETWEEN -90 AND 90),
            longitude REAL NOT NULL CHECK (longitude BETWEEN -180 AND 180),
            is_active INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        """)
        
        # 2. Users
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id TEXT PRIMARY KEY,
            organization_id TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            full_name TEXT NOT NULL,
            mobile TEXT NOT NULL,
            role TEXT NOT NULL CHECK (role IN (
                'HOSPITAL_ADMIN', 'HOSPITAL_STAFF', 'DOCTOR',
                'POLICE_ADMIN', 'COMMAND_CENTER_HEAD', 'POLICE_OFFICER', 'DISPATCH_OPERATOR'
            )),
            status TEXT NOT NULL DEFAULT 'PENDING_EMAIL_VERIFICATION' CHECK (status IN (
                'PENDING_EMAIL_VERIFICATION', 'EMAIL_VERIFIED', 'PENDING_ORGANIZATION_APPROVAL',
                'ACTIVE', 'REJECTED', 'SUSPENDED', 'DISABLED'
            )),
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            FOREIGN KEY (organization_id) REFERENCES organizations(id) ON DELETE RESTRICT
        );
        """)
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_users_org ON users(organization_id);")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_users_email ON users(email);")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_users_status ON users(status);")

        # 3. Hospital Profiles
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS hospital_profiles (
            user_id TEXT PRIMARY KEY,
            hospital_id TEXT NOT NULL,
            emergency_dept TEXT NOT NULL,
            medical_designation TEXT NOT NULL,
            staff_id TEXT NOT NULL,
            license_id TEXT,
            created_at TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY (hospital_id) REFERENCES organizations(id) ON DELETE RESTRICT
        );
        """)

        # 4. Police Profiles
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS police_profiles (
            user_id TEXT PRIMARY KEY,
            station_id TEXT NOT NULL,
            employee_id TEXT NOT NULL,
            rank TEXT NOT NULL,
            unit TEXT NOT NULL,
            division TEXT,
            created_at TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY (station_id) REFERENCES organizations(id) ON DELETE RESTRICT
        );
        """)

        # 5. Sessions
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS sessions (
            id TEXT PRIMARY KEY,
            user_id TEXT NOT NULL,
            session_token_hash TEXT NOT NULL UNIQUE,
            expires_at TEXT NOT NULL,
            revoked_at TEXT,
            last_active_at TEXT NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        );
        """)
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_sessions_token ON sessions(session_token_hash);")

        # 6. Email Verification Codes (OTP)
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS email_verification_codes (
            id TEXT PRIMARY KEY,
            user_id TEXT NOT NULL,
            email TEXT NOT NULL,
            purpose TEXT NOT NULL DEFAULT 'EMAIL_VERIFICATION',
            code_hash TEXT NOT NULL,
            attempt_count INTEGER NOT NULL DEFAULT 0,
            max_attempts INTEGER NOT NULL DEFAULT 5,
            expires_at TEXT NOT NULL,
            consumed_at TEXT,
            created_at TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        );
        """)
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_verification_email ON email_verification_codes(email, expires_at);")

        # 7. Password Reset Tokens
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS password_reset_tokens (
            id TEXT PRIMARY KEY,
            user_id TEXT NOT NULL,
            email TEXT NOT NULL,
            token_hash TEXT NOT NULL UNIQUE,
            expires_at TEXT NOT NULL,
            consumed_at TEXT,
            created_at TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        );
        """)

        # 8. Incidents
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS incidents (
            id TEXT PRIMARY KEY,
            incident_hash TEXT NOT NULL UNIQUE,
            correlation_id TEXT NOT NULL UNIQUE,
            idempotency_key TEXT UNIQUE,
            severity TEXT NOT NULL CHECK (severity IN ('CRITICAL', 'HIGH', 'MEDIUM', 'LOW')),
            status TEXT NOT NULL DEFAULT 'DETECTED' CHECK (status IN (
                'DETECTED', 'PROCESSING', 'HOSPITAL_SEARCH', 'HOSPITAL_NOTIFIED',
                'AWAITING_ACCEPTANCE', 'ACCEPTED', 'REJECTED', 'CASCADE_PENDING',
                'NEXT_HOSPITAL', 'PATROL_ASSIGNED', 'PATIENT_IN_TRANSIT',
                'ARRIVED_AT_HOSPITAL', 'TREATMENT', 'RESOLVED', 'CANCELLED'
            )),
            accident_type TEXT NOT NULL,
            location_name TEXT NOT NULL,
            latitude REAL NOT NULL CHECK (latitude BETWEEN -90 AND 90),
            longitude REAL NOT NULL CHECK (longitude BETWEEN -180 AND 180),
            speed_kmh REAL,
            airbag_deployed INTEGER DEFAULT 0,
            g_force REAL DEFAULT 0,
            primary_hospital_id TEXT,
            accepted_hospital_id TEXT,
            accepted_at TEXT,
            assigned_patrol_id TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            FOREIGN KEY (primary_hospital_id) REFERENCES organizations(id) ON DELETE SET NULL,
            FOREIGN KEY (accepted_hospital_id) REFERENCES organizations(id) ON DELETE SET NULL
        );
        """)
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_incidents_status ON incidents(status);")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_incidents_correlation ON incidents(correlation_id);")

        # 9. Hospital Rejections & Cascade Tracking
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS hospital_rejections (
            id TEXT PRIMARY KEY,
            incident_id TEXT NOT NULL,
            hospital_id TEXT NOT NULL,
            hospital_name TEXT NOT NULL,
            reason TEXT NOT NULL CHECK (reason IN (
                'NO_EMERGENCY_BED', 'ICU_CAPACITY_UNAVAILABLE', 'TRAUMA_TEAM_UNAVAILABLE',
                'HOSPITAL_TEMPORARILY_UNAVAILABLE', 'RESOURCE_LIMITATION', 'OTHER'
            )),
            explanation TEXT,
            cascaded_to_hospital_id TEXT,
            created_at TEXT NOT NULL,
            FOREIGN KEY (incident_id) REFERENCES incidents(id) ON DELETE CASCADE,
            FOREIGN KEY (hospital_id) REFERENCES organizations(id) ON DELETE RESTRICT
        );
        """)

        # 10. Patients & Clinical Data
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS patients (
            id TEXT PRIMARY KEY,
            incident_id TEXT,
            patient_code TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            age INTEGER CHECK (age >= 0 AND age <= 130),
            gender TEXT CHECK (gender IN ('Male', 'Female', 'Other', 'Unknown')),
            blood_group TEXT CHECK (blood_group IN ('A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-', 'Unknown')),
            emergency_contact TEXT,
            diagnosis TEXT,
            detailed_diagnosis TEXT,
            condition TEXT NOT NULL DEFAULT 'Awaiting Triage',
            treatment_status TEXT NOT NULL DEFAULT 'In Transit',
            admission_status TEXT NOT NULL DEFAULT 'Pending Intake',
            department TEXT DEFAULT 'Emergency Medicine',
            responsible_doctor TEXT,
            heart_rate INTEGER,
            blood_pressure TEXT,
            spo2 TEXT,
            respiratory_rate TEXT,
            temperature TEXT,
            current_lat REAL CHECK (current_lat BETWEEN -90 AND 90),
            current_lon REAL CHECK (current_lon BETWEEN -180 AND 180),
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            FOREIGN KEY (incident_id) REFERENCES incidents(id) ON DELETE SET NULL
        );
        """)
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_patients_incident ON patients(incident_id);")

        # 11. Patrols & Police Units
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS patrols (
            id TEXT PRIMARY KEY,
            station_id TEXT NOT NULL,
            unit_code TEXT NOT NULL UNIQUE,
            vehicle_model TEXT NOT NULL,
            license_plate TEXT NOT NULL,
            officer_name TEXT NOT NULL,
            officer_rank TEXT NOT NULL,
            contact_number TEXT NOT NULL,
            current_lat REAL NOT NULL CHECK (current_lat BETWEEN -90 AND 90),
            current_lon REAL NOT NULL CHECK (current_lon BETWEEN -180 AND 180),
            status TEXT NOT NULL DEFAULT 'AVAILABLE' CHECK (status IN (
                'AVAILABLE', 'ASSIGNED', 'EN_ROUTE', 'ON_SCENE', 'PATIENT_IN_TRANSIT', 'ARRIVED_AT_HOSPITAL'
            )),
            current_incident_id TEXT,
            last_ping_at TEXT NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY (station_id) REFERENCES organizations(id) ON DELETE RESTRICT,
            FOREIGN KEY (current_incident_id) REFERENCES incidents(id) ON DELETE SET NULL
        );
        """)

        # 12. Staff Members
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS staff_members (
            id TEXT PRIMARY KEY,
            hospital_id TEXT NOT NULL,
            name TEXT NOT NULL,
            role TEXT NOT NULL,
            department TEXT NOT NULL,
            availability TEXT NOT NULL DEFAULT 'AVAILABLE' CHECK (availability IN (
                'AVAILABLE', 'ON_DUTY', 'IN_SURGERY', 'ON_LEAVE'
            )),
            contact_phone TEXT NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY (hospital_id) REFERENCES organizations(id) ON DELETE RESTRICT
        );
        """)

        # 13. Hospital Departments & Capacity
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS departments (
            id TEXT PRIMARY KEY,
            hospital_id TEXT NOT NULL,
            name TEXT NOT NULL,
            code TEXT NOT NULL,
            active_staff_count INTEGER NOT NULL DEFAULT 0,
            total_beds INTEGER NOT NULL DEFAULT 20,
            available_beds INTEGER NOT NULL DEFAULT 15,
            status TEXT NOT NULL DEFAULT 'OPTIMAL',
            created_at TEXT NOT NULL,
            FOREIGN KEY (hospital_id) REFERENCES organizations(id) ON DELETE RESTRICT
        );
        """)

        # 14. Shifts
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS shifts (
            id TEXT PRIMARY KEY,
            hospital_id TEXT NOT NULL,
            staff_id TEXT NOT NULL,
            staff_name TEXT NOT NULL,
            department TEXT NOT NULL,
            shift_date TEXT NOT NULL,
            start_time TEXT NOT NULL,
            end_time TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'SCHEDULED',
            created_at TEXT NOT NULL,
            FOREIGN KEY (hospital_id) REFERENCES organizations(id) ON DELETE RESTRICT,
            FOREIGN KEY (staff_id) REFERENCES staff_members(id) ON DELETE RESTRICT
        );
        """)

        # 15. Notifications
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS notifications (
            id TEXT PRIMARY KEY,
            user_id TEXT,
            recipient_role TEXT NOT NULL,
            organization_id TEXT,
            event_type TEXT NOT NULL,
            title TEXT NOT NULL,
            message TEXT NOT NULL,
            entity_ref TEXT,
            is_read INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL
        );
        """)
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_notifications_recipient ON notifications(recipient_role, is_read);")

        # 16. Transactional Outbox Pattern for Zero Event Loss
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS outbox_events (
            id TEXT PRIMARY KEY,
            event_type TEXT NOT NULL,
            aggregate_type TEXT NOT NULL,
            aggregate_id TEXT NOT NULL,
            correlation_id TEXT NOT NULL,
            payload TEXT NOT NULL,
            created_at TEXT NOT NULL,
            published_at TEXT,
            retry_count INTEGER NOT NULL DEFAULT 0
        );
        """)
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_outbox_unprocessed ON outbox_events(published_at, created_at);")

        # 17. Operational Audit Logs (Append-Only)
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS operational_audit_logs (
            id TEXT PRIMARY KEY,
            actor_id TEXT,
            actor_email TEXT NOT NULL,
            action TEXT NOT NULL,
            entity TEXT NOT NULL,
            entity_id TEXT NOT NULL,
            correlation_id TEXT NOT NULL,
            metadata TEXT NOT NULL DEFAULT '{}',
            created_at TEXT NOT NULL
        );
        """)
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_audit_correlation ON operational_audit_logs(correlation_id);")

    logger.info("Database schemas and indexes initialized successfully.")
