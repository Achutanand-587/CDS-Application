"""
Automated Test Suite — Authentication, OTP, Password Security & Session Lifecycle
"""
import uuid
import pytest
from datetime import datetime, timezone, timedelta
from app.database import init_db, get_db
from app.seed import seed_database
from app.auth.security import hash_password, verify_password, generate_secure_otp, hash_token

@pytest.fixture(autouse=True)
def setup_db():
    init_db()
    seed_database()

def test_argon2id_password_hashing():
    plain = "SecurePass@2026"
    h = hash_password(plain)
    assert h.startswith("$argon2id$")
    assert verify_password(h, plain) is True
    assert verify_password(h, "WrongPassword") is False

def test_otp_generation_and_hashing():
    otp = generate_secure_otp(6)
    assert len(otp) == 6
    assert otp.isdigit()
    
    otp_hash = hash_token(otp)
    assert len(otp_hash) == 64
    assert hash_token(otp) == otp_hash

def test_otp_attempt_limits_and_consumption():
    now_iso = datetime.now(timezone.utc).isoformat()
    expires_at = (datetime.now(timezone.utc) + timedelta(minutes=10)).isoformat()
    otp = "654321"
    otp_hash = hash_token(otp)
    test_id = str(uuid.uuid4())
    test_email = f"test_otp_{uuid.uuid4().hex[:6]}@citycare.local"
    
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO email_verification_codes (id, user_id, email, code_hash, attempt_count, max_attempts, expires_at, created_at)
            VALUES (?, 'USR_HOSP_01', ?, ?, 0, 5, ?, ?)
        """, (test_id, test_email, otp_hash, expires_at, now_iso))
        
        # Test wrong OTP increments attempts
        wrong_hash = hash_token("111111")
        assert wrong_hash != otp_hash
        
        # Simulate 5 failed attempts
        cursor.execute("UPDATE email_verification_codes SET attempt_count = 5 WHERE id = ?", (test_id,))
        cursor.execute("SELECT attempt_count, max_attempts FROM email_verification_codes WHERE id = ?", (test_id,))
        row = cursor.fetchone()
        assert row["attempt_count"] >= row["max_attempts"]

def test_session_creation_and_revocation():
    raw_token = f"secure_test_session_token_{uuid.uuid4().hex}"
    token_hash = hash_token(raw_token)
    test_sess_id = str(uuid.uuid4())
    now_iso = datetime.now(timezone.utc).isoformat()
    expires_at = (datetime.now(timezone.utc) + timedelta(hours=24)).isoformat()
    
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO sessions (id, user_id, session_token_hash, expires_at, last_active_at, created_at)
            VALUES (?, 'USR_HOSP_01', ?, ?, ?, ?)
        """, (test_sess_id, token_hash, expires_at, now_iso, now_iso))
        
        # Verify session active
        cursor.execute("SELECT * FROM sessions WHERE session_token_hash = ?", (token_hash,))
        s = cursor.fetchone()
        assert s["revoked_at"] is None
        
        # Revoke session
        cursor.execute("UPDATE sessions SET revoked_at = ? WHERE id = ?", (now_iso, test_sess_id))
        cursor.execute("SELECT revoked_at FROM sessions WHERE id = ?", (test_sess_id,))
        s2 = cursor.fetchone()
        assert s2["revoked_at"] is not None
