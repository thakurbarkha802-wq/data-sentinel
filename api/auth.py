"""JWT authentication and bcrypt password hashing utilities."""

from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import os
import re
import secrets
from typing import Optional

import bcrypt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
import httpx
import jwt
from sqlalchemy.orm import Session

from api.database import get_db
from api.models_db import User

JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_HOURS = 24
OTP_EXPIRY_MINUTES = 10
OTP_MAX_ATTEMPTS = 5
OTP_RESEND_COOLDOWN_SECONDS = 60
_DEFAULT_DEV_SECRET = "datasentinel-local-dev-secret-change-in-production"
_DEFAULT_EMAIL_FROM = "DataSentinel <onboarding@resend.dev>"
_EMAIL_REGEX = re.compile(
    r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+$"
)

security_scheme = HTTPBearer(auto_error=False)


def is_email_verification_enabled() -> bool:
    """Returns True when RESEND_API_KEY is configured and skipping is not forced."""
    skip_flag = os.getenv("AUTH_SKIP_EMAIL_VERIFICATION", "").strip().lower()
    if skip_flag in {"1", "true", "yes"}:
        return False
    return bool(os.getenv("RESEND_API_KEY", "").strip())


def generate_otp_code() -> str:
    """Generates a cryptographically random 6-digit numeric OTP string."""
    return f"{secrets.randbelow(1_000_000):06d}"


def hash_otp(email: str, otp_code: str) -> str:
    """Computes an HMAC-SHA256 digest of email + 6-digit OTP using the app secret."""
    message = f"{email.strip().lower()}:{otp_code.strip()}".encode("utf-8")
    return hmac.new(get_jwt_secret().encode("utf-8"), message, hashlib.sha256).hexdigest()


def verify_otp_hash(email: str, otp_code: str, stored_hash: str) -> bool:
    """Constant-time verification of a submitted OTP against its stored HMAC-SHA256 hash."""
    candidate = hash_otp(email, otp_code)
    return hmac.compare_digest(candidate, stored_hash)


def ensure_utc(dt: datetime) -> datetime:
    """Normalizes naive SQLite datetimes to UTC-aware datetimes for safe comparison."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


async def send_otp_email(to_email: str, otp_code: str, full_name: str = "") -> None:
    """Sends a 6-digit verification OTP email via Resend's HTTP API."""
    api_key = os.getenv("RESEND_API_KEY", "").strip()
    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Email verification service is not configured.",
        )

    sender = os.getenv("EMAIL_FROM", _DEFAULT_EMAIL_FROM).strip() or _DEFAULT_EMAIL_FROM
    greeting = f"Hi {full_name}," if full_name.strip() else "Hello,"
    html_body = (
        f"<div style='font-family:Inter,Arial,sans-serif;max-width:480px;margin:0 auto;padding:24px;"
        f"background:#0f172a;color:#f8fafc;border-radius:12px;'>"
        f"<h2 style='margin:0 0 12px;color:#22d3ee;'>DataSentinel Verification</h2>"
        f"<p style='color:#cbd5e1;font-size:14px;'>{greeting}</p>"
        f"<p style='color:#cbd5e1;font-size:14px;'>Use the 6-digit verification code below to activate your account. "
        f"This code expires in {OTP_EXPIRY_MINUTES} minutes.</p>"
        f"<div style='margin:20px 0;padding:16px;text-align:center;font-size:28px;font-weight:700;"
        f"letter-spacing:8px;background:#1e293b;border-radius:8px;color:#ffffff;font-family:monospace;'>"
        f"{otp_code}</div>"
        f"<p style='color:#94a3b8;font-size:12px;'>If you did not request this code, you can safely ignore this email.</p>"
        f"</div>"
    )
    text_body = (
        f"{greeting}\n\n"
        f"Your DataSentinel verification code is: {otp_code}\n"
        f"This code expires in {OTP_EXPIRY_MINUTES} minutes.\n"
    )

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(
                "https://api.resend.com/emails",
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "from": sender,
                    "to": [to_email],
                    "subject": "Your DataSentinel verification code",
                    "html": html_body,
                    "text": text_body,
                },
            )
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Unable to reach email verification provider: {exc}",
        )

    if resp.status_code < 200 or resp.status_code >= 300:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Failed to send verification email. Please try again shortly.",
        )


def normalize_and_validate_email(email: str) -> str:
    """Normalizes email (strip + lowercase) and enforces strict email format."""
    normalized = (email or "").strip().lower()
    if (
        not normalized
        or len(normalized) > 254
        or ".." in normalized
        or not _EMAIL_REGEX.match(normalized)
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please enter a valid email address.",
        )

    local_part, domain_part = normalized.split("@", 1)
    if (
        not local_part
        or len(local_part) > 64
        or local_part.startswith(".")
        or local_part.endswith(".")
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please enter a valid email address.",
        )

    labels = domain_part.split(".")
    if len(labels[-1]) < 2 or any(
        not lbl or lbl.startswith("-") or lbl.endswith("-") for lbl in labels
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please enter a valid email address.",
        )

    return normalized


def get_jwt_secret() -> str:
    """Returns the JWT signing secret from environment or local dev fallback."""
    return os.environ.get("DATASENTINEL_JWT_SECRET") or _DEFAULT_DEV_SECRET


def hash_password(password: str) -> str:
    """Hashes a plaintext password with bcrypt."""
    salt = bcrypt.gensalt()
    hashed = bcrypt.hashpw(password.encode("utf-8"), salt)
    return hashed.decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verifies a plaintext password against a stored bcrypt hash."""
    try:
        return bcrypt.checkpw(
            plain_password.encode("utf-8"),
            hashed_password.encode("utf-8"),
        )
    except (ValueError, TypeError):
        return False


def create_access_token(user_id: int, email: str) -> str:
    """Creates a signed HS256 JWT access token with a 24-hour expiry."""
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "email": email,
        "iat": now,
        "exp": now + timedelta(hours=ACCESS_TOKEN_EXPIRE_HOURS),
    }
    return jwt.encode(payload, get_jwt_secret(), algorithm=JWT_ALGORITHM)


def decode_access_token(token: str) -> Optional[dict]:
    """Decodes and validates an HS256 JWT token, returning None if invalid or expired."""
    try:
        return jwt.decode(token, get_jwt_secret(), algorithms=[JWT_ALGORITHM])
    except jwt.PyJWTError:
        return None


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security_scheme),
    db: Session = Depends(get_db),
) -> User:
    """FastAPI dependency requiring a valid Bearer JWT and returning the authenticated User."""
    if credentials is None or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    payload = decode_access_token(credentials.credentials)
    if payload is None or "sub" not in payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        user_id = int(payload["sub"])
    except (ValueError, TypeError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token subject.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authenticated user no longer exists.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


def get_optional_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security_scheme),
    db: Session = Depends(get_db),
) -> Optional[User]:
    """FastAPI dependency returning the authenticated User if a valid Bearer token is present, else None."""
    if credentials is None or not credentials.credentials:
        return None

    payload = decode_access_token(credentials.credentials)
    if payload is None or "sub" not in payload:
        return None

    try:
        user_id = int(payload["sub"])
    except (ValueError, TypeError):
        return None

    return db.query(User).filter(User.id == user_id).first()
