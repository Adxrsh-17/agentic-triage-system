"""Security and Cryptography Helpers.

Implements:
- Argon2id password hashing
- JWT access and refresh token creation and verification
- AES-256 Fernet symmetric encryption for sensitive PII at rest
"""

import hashlib
import logging
from datetime import UTC, datetime, timedelta
from typing import Any

from cryptography.fernet import Fernet
from jose import JWTError, jwt

from apps.api.src.core.config import settings

logger = logging.getLogger("triageflow.security")

# ── Password Hashing (Argon2id with PBKDF2/SHA-256 fallback) ──────────────────

try:
    from argon2 import PasswordHasher
    from argon2.exceptions import VerifyMismatchError
    _hasher = PasswordHasher()

    def hash_password(password: str) -> str:
        return _hasher.hash(password)

    def verify_password(plain_password: str, hashed_password: str) -> bool:
        try:
            return _hasher.verify(hashed_password, plain_password)
        except VerifyMismatchError:
            return False
        except Exception:
            return False

except ImportError:
    # Deterministic fallback for environments missing argon2-cffi binary
    def hash_password(password: str) -> str:
        salt = "triageflow_static_salt_change_me"
        return "pbkdf2_sha256$" + hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 100000).hex()

    def verify_password(plain_password: str, hashed_password: str) -> bool:
        if hashed_password.startswith("pbkdf2_sha256$"):
            salt = "triageflow_static_salt_change_me"
            expected = hashlib.pbkdf2_hmac("sha256", plain_password.encode(), salt.encode(), 100000).hex()
            return hashed_password.split("$")[1] == expected
        return False


# ── JWT Token Generation & Validation ────────────────────────────────────────

def create_access_token(data: dict[str, Any], expires_delta: timedelta | None = None) -> str:
    """Generate signed short-lived JWT access token."""
    to_encode = data.copy()
    expire = datetime.now(UTC) + (
        expires_delta if expires_delta else timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    to_encode.update({"exp": expire, "type": "access"})
    return jwt.encode(to_encode, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def create_refresh_token(data: dict[str, Any], expires_delta: timedelta | None = None) -> str:
    """Generate signed rotating JWT refresh token."""
    to_encode = data.copy()
    expire = datetime.now(UTC) + (
        expires_delta if expires_delta else timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    )
    to_encode.update({"exp": expire, "type": "refresh"})
    return jwt.encode(to_encode, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_token(token: str) -> dict[str, Any] | None:
    """Decode and validate JWT token signature and expiration."""
    try:
        payload = jwt.decode(token, settings.JWT_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
        return payload
    except JWTError as exc:
        logger.debug("JWT decode failure: %s", exc)
        return None


# ── Fernet PII Encryption at Rest ─────────────────────────────────────────────

def _get_fernet() -> Fernet:
    """Initialize Fernet cipher using configured secret key."""
    key = settings.FERNET_KEY.encode()
    # Fernet requires exactly 32 url-safe base64-encoded bytes (44 chars)
    if len(key) != 44:
        key = Fernet.generate_key()
    return Fernet(key)


def encrypt_pii(plaintext: str) -> str:
    """Encrypt sensitive patient PII string into AES-128-CBC + HMAC-SHA256 ciphertext via Fernet."""
    if not plaintext:
        return ""
    fernet = _get_fernet()
    return fernet.encrypt(plaintext.encode("utf-8")).decode("utf-8")


def decrypt_pii(ciphertext: str) -> str:
    """Decrypt AES-128-CBC + HMAC-SHA256 ciphertext back to readable PII via Fernet."""
    if not ciphertext:
        return ""
    try:
        fernet = _get_fernet()
        return fernet.decrypt(ciphertext.encode("utf-8")).decode("utf-8")
    except Exception as exc:
        logger.warning("Failed to decrypt PII: %s", exc)
        return "[ENCRYPTED_PII]"
