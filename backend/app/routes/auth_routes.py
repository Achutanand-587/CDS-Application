"""
Emergency Operations Platform — Authentication Routes & Lifecycle
Implements Registration, Email OTP Verification, Login, Session Management, and Password Reset.
"""
import uuid
import logging
from datetime import datetime, timezone, timedelta
from fastapi import APIRouter, HTTPException, status, Response, Request, Depends
from app.database import get_db
from app.config import settings
from app.models import (
    RegisterHospitalRequest, RegisterPoliceRequest,
    VerifyOTPRequest, ResendOTPRequest, LoginRequest,
    ForgotPasswordRequest, ResetPasswordRequest
)
from app.auth.security import (
    hash_password, verify_password,
    generate_secure_otp, hash_token, generate_session_token
)
from app.auth.middleware import get_current_user
from app.services.email_service import send_verification_otp, send_password_reset_email
from app.services.audit_service import log_audit_event

logger = logging.getLogger("emergency_ops.auth_routes")
router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])

@router.post("/register/hospital")
def register_hospital_user(req: RegisterHospitalRequest):
    """Registers a hospital doctor or staff user."""
    now = datetime.now(timezone.utc)
    now_iso = now.isoformat()
    user_id = str(uuid.uuid4())
    
    with get_db() as conn:
        cursor = conn.cursor()
        
        # 1. Check existing email
        cursor.execute("SELECT id FROM users WHERE email = ?", (req.email.lower(),))
        if cursor.fetchone():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"error": {"code": "EMAIL_ALREADY_REGISTERED", "message": "An account with this email already exists."}}
            )
            
        # 2. Check organization exists
        cursor.execute("SELECT id, name, type FROM organizations WHERE id = ? AND type = 'HOSPITAL'", (req.organizationId,))
        org = cursor.fetchone()
        if not org:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={"error": {"code": "ORGANIZATION_NOT_FOUND", "message": "Selected hospital organization does not exist."}}
            )
            
        # 3. Create user in PENDING_EMAIL_VERIFICATION status
        pwd_hash = hash_password(req.password)
        role = "DOCTOR" if "doctor" in req.medicalDesignation.lower() or "surgeon" in req.medicalDesignation.lower() else "HOSPITAL_STAFF"
        
        cursor.execute("""
            INSERT INTO users (id, organization_id, email, password_hash, full_name, mobile, role, status, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, 'PENDING_EMAIL_VERIFICATION', ?, ?)
        """, (user_id, req.organizationId, req.email.lower(), pwd_hash, req.fullName, req.mobile, role, now_iso, now_iso))
        
        # 4. Create hospital profile
        cursor.execute("""
            INSERT INTO hospital_profiles (user_id, hospital_id, emergency_dept, medical_designation, staff_id, license_id, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (user_id, req.organizationId, req.emergencyDept, req.medicalDesignation, req.medicalStaffId, req.licenseId, now_iso))
        
        # 5. Generate & Persist Hashed OTP
        raw_otp = generate_secure_otp(6)
        otp_hash = hash_token(raw_otp)
        expires_at = (now + timedelta(minutes=settings.OTP_EXPIRATION_MINUTES)).isoformat()
        
        cursor.execute("""
            INSERT INTO email_verification_codes (id, user_id, email, purpose, code_hash, attempt_count, max_attempts, expires_at, created_at)
            VALUES (?, ?, ?, 'EMAIL_VERIFICATION', ?, 0, ?, ?, ?)
        """, (str(uuid.uuid4()), user_id, req.email.lower(), otp_hash, settings.OTP_MAX_ATTEMPTS, expires_at, now_iso))
        
        log_audit_event(
            action="USER_REGISTRATION",
            entity="USER",
            entity_id=user_id,
            actor_email=req.email.lower(),
            actor_id=user_id,
            metadata={"role": role, "organization": org["name"]},
            conn=conn
        )
        
    # 6. Dispatch Real Email
    email_result = send_verification_otp(req.email.lower(), raw_otp, req.fullName, settings.OTP_EXPIRATION_MINUTES)

    return {
        "success": True,
        "message": f"Verification code sent to {req.email[:2]}****@{req.email.split('@')[1]}",
        "email": req.email.lower(),
        "expiresInMinutes": settings.OTP_EXPIRATION_MINUTES,
        "emailDelivery": email_result
    }

@router.post("/register/police")
def register_police_user(req: RegisterPoliceRequest):
    """Registers a police officer or dispatch operator."""
    now = datetime.now(timezone.utc)
    now_iso = now.isoformat()
    user_id = str(uuid.uuid4())
    
    with get_db() as conn:
        cursor = conn.cursor()
        
        # 1. Check existing email
        cursor.execute("SELECT id FROM users WHERE email = ?", (req.email.lower(),))
        if cursor.fetchone():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"error": {"code": "EMAIL_ALREADY_REGISTERED", "message": "An account with this email already exists."}}
            )
            
        # 2. Check organization exists
        cursor.execute("SELECT id, name, type FROM organizations WHERE id = ? AND type = 'POLICE'", (req.organizationId,))
        org = cursor.fetchone()
        if not org:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={"error": {"code": "ORGANIZATION_NOT_FOUND", "message": "Selected police command center does not exist."}}
            )
            
        pwd_hash = hash_password(req.password)
        role = "DISPATCH_OPERATOR" if "dispatch" in req.rank.lower() or "operator" in req.rank.lower() else "POLICE_OFFICER"
        
        cursor.execute("""
            INSERT INTO users (id, organization_id, email, password_hash, full_name, mobile, role, status, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, 'PENDING_EMAIL_VERIFICATION', ?, ?)
        """, (user_id, req.organizationId, req.email.lower(), pwd_hash, req.fullName, req.mobile, role, now_iso, now_iso))
        
        cursor.execute("""
            INSERT INTO police_profiles (user_id, station_id, employee_id, rank, unit, division, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (user_id, req.organizationId, req.employeeId, req.rank, req.unit, req.division, now_iso))
        
        raw_otp = generate_secure_otp(6)
        otp_hash = hash_token(raw_otp)
        expires_at = (now + timedelta(minutes=settings.OTP_EXPIRATION_MINUTES)).isoformat()
        
        cursor.execute("""
            INSERT INTO email_verification_codes (id, user_id, email, purpose, code_hash, attempt_count, max_attempts, expires_at, created_at)
            VALUES (?, ?, ?, 'EMAIL_VERIFICATION', ?, 0, ?, ?, ?)
        """, (str(uuid.uuid4()), user_id, req.email.lower(), otp_hash, settings.OTP_MAX_ATTEMPTS, expires_at, now_iso))
        
        log_audit_event(
            action="USER_REGISTRATION",
            entity="USER",
            entity_id=user_id,
            actor_email=req.email.lower(),
            actor_id=user_id,
            metadata={"role": role, "organization": org["name"]},
            conn=conn
        )
        
    email_result = send_verification_otp(req.email.lower(), raw_otp, req.fullName, settings.OTP_EXPIRATION_MINUTES)

    return {
        "success": True,
        "message": f"Verification code sent to {req.email[:2]}****@{req.email.split('@')[1]}",
        "email": req.email.lower(),
        "expiresInMinutes": settings.OTP_EXPIRATION_MINUTES,
        "emailDelivery": email_result
    }

@router.post("/verify-otp")
def verify_otp_code(req: VerifyOTPRequest):
    """
    Verifies entered 6-digit OTP code against the hashed record.
    Enforces expiration, single-use invalidation, and 5-attempt brute-force protection.
    """
    now = datetime.now(timezone.utc)
    now_iso = now.isoformat()
    entered_otp_hash = hash_token(req.otp)
    
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT id, user_id, code_hash, attempt_count, max_attempts, expires_at, consumed_at
            FROM email_verification_codes
            WHERE email = ? AND consumed_at IS NULL
            ORDER BY created_at DESC
            LIMIT 1
        """, (req.email.lower(),))
        record = cursor.fetchone()
        
        if not record:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"error": {"code": "OTP_NOT_FOUND", "message": "No active verification code found for this email. Please request a new code."}}
            )
            
        # Check attempts
        attempts = record["attempt_count"]
        if attempts >= record["max_attempts"]:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail={"error": {"code": "MAX_ATTEMPTS_EXCEEDED", "message": "Maximum verification attempts exceeded. Please request a new code."}}
            )
            
        # Check expiration
        if record["expires_at"] < now_iso:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"error": {"code": "OTP_EXPIRED", "message": "Verification code has expired. Please request a new code."}}
            )
            
        # Validate hash
        if record["code_hash"] != entered_otp_hash:
            new_attempts = attempts + 1
            cursor.execute("UPDATE email_verification_codes SET attempt_count = ? WHERE id = ?", (new_attempts, record["id"]))
            remaining = record["max_attempts"] - new_attempts
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"error": {"code": "INVALID_OTP", "message": f"Invalid verification code. Attempts remaining: {remaining}"}}
            )
            
        # Mark OTP as consumed
        cursor.execute("UPDATE email_verification_codes SET consumed_at = ? WHERE id = ?", (now_iso, record["id"]))
        
        # Advance user state to EMAIL_VERIFIED / PENDING_ORGANIZATION_APPROVAL
        cursor.execute("""
            UPDATE users
            SET status = 'PENDING_ORGANIZATION_APPROVAL',
                updated_at = ?
            WHERE id = ?
        """, (now_iso, record["user_id"]))
        
        log_audit_event(
            action="EMAIL_VERIFIED",
            entity="USER",
            entity_id=record["user_id"],
            actor_email=req.email.lower(),
            actor_id=record["user_id"],
            conn=conn
        )

    return {
        "success": True,
        "message": "Email successfully verified! Your account is now pending organization administrator approval.",
        "status": "PENDING_ORGANIZATION_APPROVAL"
    }

@router.post("/resend-otp")
def resend_otp_code(req: ResendOTPRequest):
    """Generates and sends a new OTP code if cooldown has elapsed."""
    now = datetime.now(timezone.utc)
    now_iso = now.isoformat()
    
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT id, full_name, status FROM users WHERE email = ?", (req.email.lower(),))
        user = cursor.fetchone()
        if not user:
            raise HTTPException(status_code=404, detail={"error": {"code": "USER_NOT_FOUND", "message": "No account found with this email."}})
            
        # Check cooldown
        cursor.execute("""
            SELECT created_at FROM email_verification_codes
            WHERE email = ?
            ORDER BY created_at DESC
            LIMIT 1
        """, (req.email.lower(),))
        last_otp = cursor.fetchone()
        
        if last_otp:
            last_created = datetime.fromisoformat(last_otp["created_at"])
            elapsed_sec = (now - last_created).total_seconds()
            if elapsed_sec < settings.OTP_RESEND_COOLDOWN_SECONDS:
                wait_sec = int(settings.OTP_RESEND_COOLDOWN_SECONDS - elapsed_sec)
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail={"error": {"code": "COOLDOWN_ACTIVE", "message": f"Please wait {wait_sec} seconds before requesting another code."}}
                )
                
        # Invalidate previous unconsumed codes
        cursor.execute("UPDATE email_verification_codes SET consumed_at = ? WHERE email = ? AND consumed_at IS NULL", (now_iso, req.email.lower()))
        
        # Generate new OTP
        raw_otp = generate_secure_otp(6)
        otp_hash = hash_token(raw_otp)
        expires_at = (now + timedelta(minutes=settings.OTP_EXPIRATION_MINUTES)).isoformat()
        
        cursor.execute("""
            INSERT INTO email_verification_codes (id, user_id, email, purpose, code_hash, attempt_count, max_attempts, expires_at, created_at)
            VALUES (?, ?, ?, 'EMAIL_VERIFICATION', ?, 0, ?, ?, ?)
        """, (str(uuid.uuid4()), user["id"], req.email.lower(), otp_hash, settings.OTP_MAX_ATTEMPTS, expires_at, now_iso))
        
    email_result = send_verification_otp(req.email.lower(), raw_otp, user["full_name"], settings.OTP_EXPIRATION_MINUTES)
    return {
        "success": True,
        "message": f"A new verification code has been dispatched to {req.email.lower()}.",
        "expiresInMinutes": settings.OTP_EXPIRATION_MINUTES,
        "emailDelivery": email_result
    }

@router.post("/login")
def login_user(req: LoginRequest, response: Response):
    """
    Authenticates user, validates account lifecycle status, creates session,
    and returns role + organization routing metadata.
    """
    now = datetime.now(timezone.utc)
    now_iso = now.isoformat()
    
    with get_db() as conn:
        cursor = conn.cursor()
        
        # Look up by email or staff/employee ID
        cursor.execute("""
            SELECT u.id, u.organization_id, u.email, u.password_hash, u.full_name, u.role, u.status,
                   o.name as organization_name, o.type as organization_type
            FROM users u
            JOIN organizations o ON u.organization_id = o.id
            LEFT JOIN hospital_profiles hp ON u.id = hp.user_id
            LEFT JOIN police_profiles pp ON u.id = pp.user_id
            WHERE u.email = ? OR hp.staff_id = ? OR pp.employee_id = ?
        """, (req.identifier.lower(), req.identifier, req.identifier))
        user = cursor.fetchone()
        
        if not user or not verify_password(user["password_hash"], req.password):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail={"error": {"code": "INVALID_CREDENTIALS", "message": "Invalid email/ID or password."}}
            )
            
        # Account status verification
        if user["status"] == "PENDING_EMAIL_VERIFICATION":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={"error": {"code": "EMAIL_NOT_VERIFIED", "message": "Your email has not been verified. Please enter the OTP sent to your inbox."}}
            )
        elif user["status"] == "PENDING_ORGANIZATION_APPROVAL":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={"error": {"code": "ACCOUNT_PENDING_APPROVAL", "message": "Your account has verified email and is currently awaiting administrator approval."}}
            )
        elif user["status"] == "REJECTED":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={"error": {"code": "ACCOUNT_REJECTED", "message": "Your account registration was rejected by the organization administrator."}}
            )
        elif user["status"] == "SUSPENDED" or user["status"] == "DISABLED":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={"error": {"code": "ACCOUNT_SUSPENDED", "message": "This account is currently suspended. Contact your precinct or hospital lead."}}
            )
            
        # Issue high-entropy session token
        raw_session_token = generate_session_token()
        session_token_hash = hash_token(raw_session_token)
        session_id = str(uuid.uuid4())
        session_expiry = (now + timedelta(hours=settings.SESSION_EXPIRATION_HOURS)).isoformat()
        
        cursor.execute("""
            INSERT INTO sessions (id, user_id, session_token_hash, expires_at, last_active_at, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (session_id, user["id"], session_token_hash, session_expiry, now_iso, now_iso))
        
        log_audit_event(
            action="USER_LOGIN",
            entity="SESSION",
            entity_id=session_id,
            actor_email=user["email"],
            actor_id=user["id"],
            metadata={"role": user["role"], "organization": user["organization_name"]},
            conn=conn
        )

    # Set secure HttpOnly Cookie
    response.set_cookie(
        key="__Host-Session",
        value=raw_session_token,
        httponly=True,
        secure=settings.SESSION_COOKIE_SECURE,
        samesite="lax",
        max_age=settings.SESSION_EXPIRATION_HOURS * 3600,
        path="/"
    )

    dashboard_route = "/hospital" if user["organization_type"] == "HOSPITAL" else "/police"

    return {
        "success": True,
        "token": raw_session_token,
        "user": {
            "id": user["id"],
            "email": user["email"],
            "fullName": user["full_name"],
            "role": user["role"],
            "organizationId": user["organization_id"],
            "organizationName": user["organization_name"],
            "organizationType": user["organization_type"],
            "dashboardRoute": dashboard_route
        }
    }

@router.get("/me")
def get_authenticated_profile(current_user: dict = Depends(get_current_user)):
    """Returns current user identity, role, and organization."""
    return {"success": True, "user": current_user}

@router.post("/logout")
def logout_user(response: Response, current_user: dict = Depends(get_current_user)):
    """Revokes session server-side and clears cookie."""
    now_iso = datetime.now(timezone.utc).isoformat()
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("UPDATE sessions SET revoked_at = ? WHERE id = ?", (now_iso, current_user["sessionId"]))
        
    response.delete_cookie(key="__Host-Session", path="/")
    return {"success": True, "message": "Successfully signed out."}

@router.post("/forgot-password")
def request_password_reset(req: ForgotPasswordRequest):
    """Generates single-use password reset token and emails it to the user."""
    now = datetime.now(timezone.utc)
    now_iso = now.isoformat()
    
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT id, full_name FROM users WHERE email = ?", (req.email.lower(),))
        user = cursor.fetchone()
        
        if user:
            raw_token = str(uuid.uuid4())
            token_hash = hash_token(raw_token)
            expires_at = (now + timedelta(minutes=15)).isoformat()
            
            cursor.execute("""
                INSERT INTO password_reset_tokens (id, user_id, email, token_hash, expires_at, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (str(uuid.uuid4()), user["id"], req.email.lower(), token_hash, expires_at, now_iso))
            
            send_password_reset_email(req.email.lower(), raw_token, user["full_name"])

    return {
        "success": True,
        "message": "If an account exists with this email, password reset instructions have been dispatched."
    }

@router.post("/reset-password")
def reset_password(req: ResetPasswordRequest):
    """Verifies reset token and updates password."""
    now = datetime.now(timezone.utc)
    now_iso = now.isoformat()
    token_hash = hash_token(req.token)
    
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT id, user_id, expires_at, consumed_at
            FROM password_reset_tokens
            WHERE email = ? AND token_hash = ?
        """, (req.email.lower(), token_hash))
        token_record = cursor.fetchone()
        
        if not token_record or token_record["consumed_at"] is not None or token_record["expires_at"] < now_iso:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"error": {"code": "INVALID_RESET_TOKEN", "message": "Reset token is invalid or has expired."}}
            )
            
        new_pwd_hash = hash_password(req.newPassword)
        cursor.execute("UPDATE users SET password_hash = ?, updated_at = ? WHERE id = ?", (new_pwd_hash, now_iso, token_record["user_id"]))
        cursor.execute("UPDATE password_reset_tokens SET consumed_at = ? WHERE id = ?", (now_iso, token_record["id"]))
        
        # Invalidate all active sessions for this user
        cursor.execute("UPDATE sessions SET revoked_at = ? WHERE user_id = ?", (now_iso, token_record["user_id"]))
        
        log_audit_event(
            action="PASSWORD_RESET_COMPLETED",
            entity="USER",
            entity_id=token_record["user_id"],
            actor_email=req.email.lower(),
            actor_id=token_record["user_id"],
            conn=conn
        )

    return {"success": True, "message": "Password successfully updated. Please sign in with your new password."}
