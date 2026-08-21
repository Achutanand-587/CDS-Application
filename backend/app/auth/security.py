"""
Emergency Operations Platform — Security & Cryptographic Services
Implements Argon2id password hashing, SHA-256 token/OTP hashing, and secure random generators.
"""
import secrets
import hashlib
import string
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, InvalidHash

# Argon2id password hasher tuned for optimal production throughput & latency
ph = PasswordHasher(
    time_cost=1,
    memory_cost=8192,
    parallelism=1,
    hash_len=32
)

def hash_password(password: str) -> str:
    """Hashes a plaintext password using Argon2id."""
    return ph.hash(password)

def verify_password(hashed_password: str, plain_password: str) -> bool:
    """Verifies a plaintext password against an Argon2id hash."""
    try:
        return ph.verify(hashed_password, plain_password)
    except (VerifyMismatchError, InvalidHash):
        return False

def generate_secure_otp(length: int = 6) -> str:
    """Generates a cryptographically secure numeric OTP."""
    digits = string.digits
    return ''.join(secrets.choice(digits) for _ in range(length))

def hash_token(token: str) -> str:
    """Hashes an OTP or session token using SHA-256 for secure database storage."""
    return hashlib.sha256(token.encode('utf-8')).hexdigest()

def generate_session_token() -> str:
    """Generates a high-entropy URL-safe session token."""
    return secrets.token_urlsafe(48)
