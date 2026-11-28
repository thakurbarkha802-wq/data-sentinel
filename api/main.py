"""FastAPI REST Application for DataSentinel Data Quality Platform.
"""

from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
import io
import json
import math
import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from sqlalchemy.orm import Session

from api.auth import (
    OTP_EXPIRY_MINUTES,
    OTP_MAX_ATTEMPTS,
    OTP_RESEND_COOLDOWN_SECONDS,
    create_access_token,
    ensure_utc,
    generate_otp_code,
    get_current_user,
    get_optional_current_user,
    hash_otp,
    hash_password,
    is_email_verification_enabled,
    normalize_and_validate_email,
    send_otp_email,
    verify_otp_hash,
    verify_password,
)
from api.database import get_db, init_db
from api.ml_anomaly import detect_anomalies_from_csv_bytes
from api.models_db import AuditHistory, EmailVerification, User
from api.rate_limit import enforce_rate_limit
from api.schemas import (
    AnomalyResponse,
    AuditHistoryDetailResponse,
    AuditHistorySummaryResponse,
    AuditResponse,
    AuthResponse,
    ColumnProfileResponse,
    DemoResponse,
    HealthResponse,
    ProfileResponse,
    RegisterPendingResponse,
    RemediationSummaryResponse,
    ResendOtpRequest,
    RuleSpec,
    UserLoginRequest,
    UserRegisterRequest,
    UserResponse,
    VerifyOtpRequest,
)
from core.analyzer import DataSentinel
from core.dashboard_helpers import (
    MAX_UPLOAD_SIZE_BYTES,
    generate_dataset_profiles,
    generate_remediation_exports,
)
from core.export import sanitize_file_path, serialize_report
from core.loader import DataSentinelError
from core.profiler import ColumnProfile, infer_rules_from_profiles
from core.rules import ColumnRule

@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initializes SQLite tables on application startup."""
    init_db()
    yield


app = FastAPI(
    title="DataSentinel REST API",
    version="1.0.0",
    description="High-performance data quality auditing, zero-config profiling, and automated remediation engine.",
    lifespan=lifespan,
)

# Ensure tables are ready even when TestClient is invoked without lifespan context
init_db()

# CORS Configuration (comma-separated CORS_ORIGINS env var, supporting '*' or specific URLs, with local dev fallback)
_default_cors_origins = ["http://localhost:5173", "http://127.0.0.1:5173"]
_raw_cors_origins = os.getenv("CORS_ORIGINS", "")
_cors_origins = [
    origin.strip().rstrip("/")
    for origin in _raw_cors_origins.split(",")
    if origin.strip()
] or _default_cors_origins
_allow_wildcard_cors = "*" in _cors_origins

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] if _allow_wildcard_cors else _cors_origins,
    allow_credentials=not _allow_wildcard_cors,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    """Attaches standard defensive HTTP security headers to all responses."""
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


MAX_UPLOAD_BYTES = 15 * 1024 * 1024  # 15 MB
UPLOAD_CHUNK_SIZE_BYTES = 1024 * 1024  # 1 MB chunks


def _column_rule_to_spec(rule: ColumnRule) -> RuleSpec:
    """Converts a core ColumnRule to a Pydantic RuleSpec."""
    return RuleSpec(
        column=rule.column,
        data_type=rule.data_type,
        min_value=rule.min_value,
        max_value=rule.max_value,
        min_length=rule.min_length,
        max_length=rule.max_length,
    )


def _column_profile_to_response(prof: ColumnProfile) -> ColumnProfileResponse:
    """Converts a core ColumnProfile to a Pydantic ColumnProfileResponse."""
    suggested_spec = _column_rule_to_spec(prof.suggested_rule) if prof.suggested_rule else None
    return ColumnProfileResponse(
        column=prof.column,
        non_blank_count=prof.non_blank_count,
        distinct_count=prof.distinct_count,
        inferred_type=prof.inferred_type,
        semantic_pattern=prof.semantic_pattern,
        confidence=prof.confidence,
        observed_min=prof.observed_min,
        observed_max=prof.observed_max,
        observed_min_length=prof.observed_min_length,
        observed_max_length=prof.observed_max_length,
        suggested_rule=suggested_spec,
    )


async def _read_and_validate_upload(file: UploadFile) -> bytes:
    """Validates .csv extension, reads upload in 1 MB chunks, and enforces MAX_UPLOAD_BYTES."""
    filename = (file.filename or "").strip()
    if not filename.lower().endswith(".csv"):
        raise HTTPException(
            status_code=400,
            detail="Only .csv files are supported.",
        )

    chunks: List[bytes] = []
    total_bytes = 0
    while True:
        chunk = await file.read(UPLOAD_CHUNK_SIZE_BYTES)
        if not chunk:
            break
        total_bytes += len(chunk)
        if total_bytes > MAX_UPLOAD_BYTES:
            raise HTTPException(
                status_code=413,
                detail="File too large. Maximum allowed size is 15 MB.",
            )
        chunks.append(chunk)
    return b"".join(chunks)


def _decode_csv_content(file_bytes: bytes) -> str:
    """Decodes CSV content using utf-8-sig, raising HTTP 400 on decode failure."""
    try:
        return file_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as e:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid file encoding: File must be UTF-8 encoded text ({e}).",
        )


def _parse_rules_json(rules_json: Optional[str]) -> Dict[str, ColumnRule]:
    """Parses and validates JSON rules payload into a Dict[str, ColumnRule]."""
    if not rules_json or not rules_json.strip():
        return {}

    try:
        raw_data = json.loads(rules_json)
    except json.JSONDecodeError as e:
        raise HTTPException(status_code=400, detail=f"Invalid rules_json syntax: {e}")

    rules_map: Dict[str, ColumnRule] = {}

    if isinstance(raw_data, dict):
        for col_name, spec_dict in raw_data.items():
            if not isinstance(spec_dict, dict):
                raise HTTPException(
                    status_code=400,
                    detail=f"Rule configuration for column '{col_name}' must be an object.",
                )
            if "column" not in spec_dict:
                spec_dict["column"] = col_name
            try:
                spec_obj = RuleSpec(**spec_dict)
                rules_map[col_name] = spec_obj.to_column_rule()
            except (ValueError, TypeError, ValidationError) as e:
                raise HTTPException(
                    status_code=400,
                    detail=f"Invalid rule specification for column '{col_name}': {e}",
                )
    elif isinstance(raw_data, list):
        for spec_dict in raw_data:
            if not isinstance(spec_dict, dict):
                raise HTTPException(
                    status_code=400,
                    detail="Each element in rules array must be an object.",
                )
            try:
                spec_obj = RuleSpec(**spec_dict)
                rules_map[spec_obj.column] = spec_obj.to_column_rule()
            except (ValueError, TypeError, ValidationError) as e:
                col = spec_dict.get("column", "unknown")
                raise HTTPException(
                    status_code=400,
                    detail=f"Invalid rule specification for column '{col}': {e}",
                )
    else:
        raise HTTPException(
            status_code=400,
            detail="rules_json must be a JSON object or array of rule specifications.",
        )

    return rules_map


async def _issue_and_send_otp(
    db: Session,
    user: User,
    enforce_cooldown: bool = False,
) -> None:
    """Generates a hashed 6-digit OTP, enforces resend cooldown, sends email, and persists."""
    now = datetime.now(timezone.utc)
    if enforce_cooldown:
        latest = (
            db.query(EmailVerification)
            .filter(EmailVerification.user_id == user.id)
            .order_by(EmailVerification.created_at.desc(), EmailVerification.id.desc())
            .first()
        )
        if latest is not None:
            elapsed = (now - ensure_utc(latest.created_at)).total_seconds()
            if elapsed < OTP_RESEND_COOLDOWN_SECONDS:
                retry_after = max(1, int(math.ceil(OTP_RESEND_COOLDOWN_SECONDS - elapsed)))
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail=f"Please wait {retry_after}s before requesting a new verification code.",
                    headers={"Retry-After": str(retry_after)},
                )

    otp_code = generate_otp_code()
    await send_otp_email(user.email, otp_code, user.full_name)

    db.query(EmailVerification).filter(EmailVerification.user_id == user.id).delete()
    record = EmailVerification(
        user_id=user.id,
        email=user.email,
        otp_hash=hash_otp(user.email, otp_code),
        expires_at=now + timedelta(minutes=OTP_EXPIRY_MINUTES),
        attempts=0,
        created_at=now,
    )
    db.add(record)
    db.commit()


@app.post("/api/v1/auth/register", response_model=Union[AuthResponse, RegisterPendingResponse])
async def register_user(
    payload: UserRegisterRequest,
    db: Session = Depends(get_db),
):
    """Registers a new user account, returning a JWT or initiating 6-digit email OTP verification."""
    normalized_email = normalize_and_validate_email(payload.email)
    verification_required = is_email_verification_enabled()

    existing = db.query(User).filter(User.email == normalized_email).first()
    if existing is not None:
        if not verification_required or existing.is_verified:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="An account with this email already exists.",
            )
        existing.full_name = payload.full_name.strip()
        existing.hashed_password = hash_password(payload.password)
        db.commit()
        db.refresh(existing)
        await _issue_and_send_otp(db, existing, enforce_cooldown=True)
        return JSONResponse(
            status_code=status.HTTP_202_ACCEPTED,
            content=RegisterPendingResponse(
                requires_verification=True,
                email=existing.email,
                message="A 6-digit verification code has been sent to your email.",
            ).model_dump(),
        )

    user = User(
        full_name=payload.full_name.strip(),
        email=normalized_email,
        hashed_password=hash_password(payload.password),
        is_verified=not verification_required,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    if verification_required:
        await _issue_and_send_otp(db, user, enforce_cooldown=False)
        return JSONResponse(
            status_code=status.HTTP_202_ACCEPTED,
            content=RegisterPendingResponse(
                requires_verification=True,
                email=user.email,
                message="A 6-digit verification code has been sent to your email.",
            ).model_dump(),
        )

    token = create_access_token(user_id=user.id, email=user.email)
    return AuthResponse(
        access_token=token,
        token_type="bearer",
        user=UserResponse.model_validate(user),
    )


@app.post("/api/v1/auth/verify-otp", response_model=AuthResponse)
async def verify_email_otp(
    payload: VerifyOtpRequest,
    db: Session = Depends(get_db),
) -> AuthResponse:
    """Verifies a 6-digit email OTP, activates the user, and returns a JWT access token."""
    normalized_email = normalize_and_validate_email(payload.email)
    otp_clean = payload.otp.strip()
    if len(otp_clean) != 6 or not otp_clean.isdigit():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Verification code must be a 6-digit number.",
        )

    user = db.query(User).filter(User.email == normalized_email).first()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No account found for this email address.",
        )

    if user.is_verified:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Account is already verified. Please sign in.",
        )

    record = (
        db.query(EmailVerification)
        .filter(EmailVerification.user_id == user.id)
        .order_by(EmailVerification.created_at.desc(), EmailVerification.id.desc())
        .first()
    )
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No active verification code found. Please request a new code.",
        )

    now = datetime.now(timezone.utc)
    if ensure_utc(record.expires_at) < now:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Verification code has expired. Please request a new code.",
        )

    if record.attempts >= OTP_MAX_ATTEMPTS:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many failed attempts. Please request a new verification code.",
        )

    if not verify_otp_hash(normalized_email, otp_clean, record.otp_hash):
        record.attempts += 1
        db.commit()
        if record.attempts >= OTP_MAX_ATTEMPTS:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many failed attempts. Please request a new verification code.",
            )
        remaining = OTP_MAX_ATTEMPTS - record.attempts
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid verification code. {remaining} attempt(s) remaining.",
        )

    user.is_verified = True
    db.query(EmailVerification).filter(EmailVerification.user_id == user.id).delete()
    db.commit()
    db.refresh(user)

    token = create_access_token(user_id=user.id, email=user.email)
    return AuthResponse(
        access_token=token,
        token_type="bearer",
        user=UserResponse.model_validate(user),
    )


@app.post("/api/v1/auth/resend-otp")
async def resend_email_otp(
    payload: ResendOtpRequest,
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Issues a fresh 6-digit OTP email while enforcing resend cooldown."""
    normalized_email = normalize_and_validate_email(payload.email)
    user = db.query(User).filter(User.email == normalized_email).first()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No account found for this email address.",
        )
    if user.is_verified:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Account is already verified. Please sign in.",
        )

    await _issue_and_send_otp(db, user, enforce_cooldown=True)
    return {
        "message": "A new 6-digit verification code has been sent.",
        "email": user.email,
        "cooldown_seconds": OTP_RESEND_COOLDOWN_SECONDS,
    }


@app.post("/api/v1/auth/login", response_model=AuthResponse)
async def login_user(
    payload: UserLoginRequest,
    db: Session = Depends(get_db),
):
    """Authenticates an existing user and returns a JWT access token."""
    normalized_email = normalize_and_validate_email(payload.email)
    user = db.query(User).filter(User.email == normalized_email).first()
    if user is None or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    if is_email_verification_enabled() and not user.is_verified:
        return JSONResponse(
            status_code=status.HTTP_403_FORBIDDEN,
            content={
                "detail": "Email not verified. Please enter the 6-digit verification code sent to your email.",
                "requires_verification": True,
                "email": user.email,
            },
        )

    token = create_access_token(user_id=user.id, email=user.email)
    return AuthResponse(
        access_token=token,
        token_type="bearer",
        user=UserResponse.model_validate(user),
    )


@app.get("/api/v1/auth/me", response_model=UserResponse)
async def get_me(current_user: User = Depends(get_current_user)) -> UserResponse:
    """Returns the currently authenticated user profile."""
    return UserResponse.model_validate(current_user)


@app.get("/api/v1/history", response_model=List[AuditHistorySummaryResponse])
async def list_audit_history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[AuditHistorySummaryResponse]:
    """Lists persisted audits for the logged-in user (newest first)."""
    records = (
        db.query(AuditHistory)
        .filter(AuditHistory.user_id == current_user.id)
        .order_by(AuditHistory.created_at.desc(), AuditHistory.id.desc())
        .all()
    )
    return [AuditHistorySummaryResponse.model_validate(r) for r in records]


@app.get("/api/v1/history/{audit_id}", response_model=AuditHistoryDetailResponse)
async def get_audit_history_detail(
    audit_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AuditHistoryDetailResponse:
    """Returns the full saved audit payload if owned by the logged-in user."""
    record = (
        db.query(AuditHistory)
        .filter(AuditHistory.id == audit_id, AuditHistory.user_id == current_user.id)
        .first()
    )
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Audit history record not found.",
        )

    try:
        saved_payload = json.loads(record.report_json)
    except json.JSONDecodeError:
        saved_payload = {"report": {}, "profiles": {}, "active_rules": {}}

    return AuditHistoryDetailResponse(
        id=record.id,
        filename=record.filename,
        total_rows=record.total_rows,
        total_columns=record.total_columns,
        overall_score=record.overall_score,
        completeness_score=record.completeness_score,
        validity_score=record.validity_score,
        uniqueness_score=record.uniqueness_score,
        total_issues=record.total_issues,
        created_at=record.created_at,
        report=saved_payload.get("report", {}),
        profiles=saved_payload.get("profiles", {}),
        active_rules=saved_payload.get("active_rules", {}),
    )


@app.delete("/api/v1/history/{audit_id}")
async def delete_audit_history(
    audit_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Deletes a saved audit owned by the logged-in user."""
    record = (
        db.query(AuditHistory)
        .filter(AuditHistory.id == audit_id, AuditHistory.user_id == current_user.id)
        .first()
    )
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Audit history record not found.",
        )

    db.delete(record)
    db.commit()
    return {"status": "deleted", "id": audit_id}


@app.get("/api/v1/health", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    """Returns engine health and operational status."""
    return HealthResponse(status="ok", engine="DataSentinel", version="1.0.0")


@app.get("/api/v1/demo", response_model=DemoResponse)
async def get_demo() -> DemoResponse:
    """Audits and remediates the included sample.csv demo dataset."""
    demo_path = Path(__file__).resolve().parent.parent / "sample.csv"
    if not demo_path.exists():
        raise HTTPException(status_code=404, detail="Demo file sample.csv not found.")

    try:
        file_bytes = demo_path.read_bytes()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to read demo file: {e}")

    # Standard demo rule for sample.csv
    demo_rules = {"age": ColumnRule(column="age", data_type="int", min_value=0, max_value=120)}

    # Generate profiling & suggested rules
    raw_profiles = generate_dataset_profiles(file_bytes)
    profiles_resp = {c: _column_profile_to_response(p) for c, p in raw_profiles.items()}
    raw_suggested = infer_rules_from_profiles(raw_profiles)
    suggested_resp = {c: _column_rule_to_spec(r) for c, r in raw_suggested.items()}

    # Execute audit
    analyzer = DataSentinel(rules=demo_rules)
    try:
        report = analyzer.analyze_file(demo_path)
    except DataSentinelError as e:
        raise HTTPException(status_code=400, detail=str(e))

    report_dict = serialize_report(report, display_name="sample.csv")

    # Generate remediation split
    remediation = generate_remediation_exports(file_bytes, rules=demo_rules, neutralize_formulas=True)
    remediation_resp = RemediationSummaryResponse(
        total_rows=remediation.total_rows,
        clean_rows_count=remediation.clean_rows_count,
        quarantined_rows_count=remediation.quarantined_rows_count,
        clean_csv=remediation.clean_csv,
        quarantine_csv=remediation.quarantine_csv,
    )

    return DemoResponse(
        report=report_dict,
        profiles=profiles_resp,
        suggested_rules=suggested_resp,
        remediation=remediation_resp,
    )


@app.post("/api/v1/profile", response_model=ProfileResponse)
async def profile_dataset(
    file: UploadFile = File(...),
    _: None = Depends(enforce_rate_limit),
) -> ProfileResponse:
    """Profiles an uploaded CSV dataset and auto-infers validation rules."""
    file_bytes = await _read_and_validate_upload(file)
    _ = _decode_csv_content(file_bytes)

    try:
        raw_profiles = generate_dataset_profiles(file_bytes)
    except DataSentinelError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Dataset profiling error: {e}")

    profiles_resp = {c: _column_profile_to_response(p) for c, p in raw_profiles.items()}
    raw_suggested = infer_rules_from_profiles(raw_profiles)
    suggested_resp = {c: _column_rule_to_spec(r) for c, r in raw_suggested.items()}

    return ProfileResponse(profiles=profiles_resp, suggested_rules=suggested_resp)


@app.post("/api/v1/audit", response_model=AuditResponse)
async def audit_dataset(
    file: UploadFile = File(...),
    rules_json: Optional[str] = Form(None),
    auto_rules: bool = Form(False),
    current_user: Optional[User] = Depends(get_optional_current_user),
    db: Session = Depends(get_db),
    _: None = Depends(enforce_rate_limit),
) -> AuditResponse:
    """Performs real-time quality auditing on an uploaded CSV file."""
    file_bytes = await _read_and_validate_upload(file)
    csv_text = _decode_csv_content(file_bytes)
    display_name = sanitize_file_path(file.filename or "uploaded.csv")

    try:
        raw_profiles = generate_dataset_profiles(file_bytes)
    except DataSentinelError as e:
        raise HTTPException(status_code=400, detail=str(e))

    profiles_resp = {c: _column_profile_to_response(p) for c, p in raw_profiles.items()}

    # Configure active rules
    if auto_rules:
        active_rules = infer_rules_from_profiles(raw_profiles)
    elif rules_json:
        active_rules = _parse_rules_json(rules_json)
    else:
        active_rules = {}

    analyzer = DataSentinel(rules=active_rules)
    try:
        report = analyzer.analyze_stream(io.StringIO(csv_text), file_path=display_name)
    except DataSentinelError as e:
        raise HTTPException(status_code=400, detail=str(e))

    report_dict = serialize_report(report, display_name=display_name)
    active_rules_resp = {c: _column_rule_to_spec(r) for c, r in active_rules.items()}

    history_id: Optional[int] = None
    if current_user is not None:
        total_issues = (
            report.total_issues_count
            if report.total_issues_count is not None
            else len(report.issues)
        )
        persisted_payload = {
            "report": report_dict,
            "profiles": {c: p.model_dump() for c, p in profiles_resp.items()},
            "active_rules": {c: r.model_dump() for c, r in active_rules_resp.items()},
        }
        record = AuditHistory(
            user_id=current_user.id,
            filename=display_name,
            total_rows=report.total_rows,
            total_columns=report.total_columns,
            overall_score=report.scores.overall,
            completeness_score=report.scores.completeness,
            validity_score=report.scores.validity,
            uniqueness_score=report.scores.uniqueness,
            total_issues=total_issues,
            report_json=json.dumps(persisted_payload),
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        history_id = record.id

    return AuditResponse(
        report=report_dict,
        profiles=profiles_resp,
        active_rules=active_rules_resp,
        history_id=history_id,
    )


@app.post("/api/v1/remediate", response_model=RemediationSummaryResponse)
async def remediate_dataset(
    file: UploadFile = File(...),
    rules_json: Optional[str] = Form(None),
    auto_rules: bool = Form(False),
    neutralize_formulas: bool = Form(True),
    _: None = Depends(enforce_rate_limit),
) -> RemediationSummaryResponse:
    """Splits an uploaded CSV into clean vs. quarantined datasets with failure annotations."""
    file_bytes = await _read_and_validate_upload(file)
    _ = _decode_csv_content(file_bytes)

    if auto_rules:
        raw_profiles = generate_dataset_profiles(file_bytes)
        active_rules = infer_rules_from_profiles(raw_profiles)
    elif rules_json:
        active_rules = _parse_rules_json(rules_json)
    else:
        active_rules = {}

    try:
        remediation = generate_remediation_exports(
            file_bytes,
            rules=active_rules,
            neutralize_formulas=neutralize_formulas,
        )
    except DataSentinelError as e:
        raise HTTPException(status_code=400, detail=str(e))

    return RemediationSummaryResponse(
        total_rows=remediation.total_rows,
        clean_rows_count=remediation.clean_rows_count,
        quarantined_rows_count=remediation.quarantined_rows_count,
        clean_csv=remediation.clean_csv,
        quarantine_csv=remediation.quarantine_csv,
    )


@app.post("/api/v1/anomalies", response_model=AnomalyResponse)
async def detect_anomalies_endpoint(
    file: UploadFile = File(...),
    contamination: float = Form(0.05),
    _: None = Depends(enforce_rate_limit),
) -> AnomalyResponse:
    """Runs unsupervised IsolationForest anomaly detection on numeric CSV columns."""
    if not (0.001 <= contamination <= 0.5):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="contamination must be between 0.001 and 0.5.",
        )

    file_bytes = await _read_and_validate_upload(file)
    _ = _decode_csv_content(file_bytes)

    try:
        result = detect_anomalies_from_csv_bytes(file_bytes, contamination=contamination)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Anomaly detection error: {e}")

    return AnomalyResponse(**result)
