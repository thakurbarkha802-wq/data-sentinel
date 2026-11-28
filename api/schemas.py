"""Pydantic request and response schemas for DataSentinel REST API.
"""

from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field

from core.rules import ColumnRule


class RuleSpec(BaseModel):
    """Specification for configuring a column validation rule."""
    column: str = Field(..., description="Target column name")
    data_type: Optional[str] = Field(None, description="Expected type: 'int', 'float', 'str', or None")
    min_value: Optional[float] = Field(None, description="Minimum numeric value allowed")
    max_value: Optional[float] = Field(None, description="Maximum numeric value allowed")
    min_length: Optional[int] = Field(None, description="Minimum string length allowed")
    max_length: Optional[int] = Field(None, description="Maximum string length allowed")

    def to_column_rule(self) -> ColumnRule:
        """Converts RuleSpec to a core ColumnRule, running all constructor validations."""
        return ColumnRule(
            column=self.column,
            data_type=self.data_type,
            min_value=self.min_value,
            max_value=self.max_value,
            min_length=self.min_length,
            max_length=self.max_length,
        )


class HealthResponse(BaseModel):
    """System health and engine version status."""
    status: str = "ok"
    engine: str = "DataSentinel"
    version: str = "1.0.0"


class ColumnProfileResponse(BaseModel):
    """Inferred profile and semantic statistics for a tabular column."""
    column: str
    non_blank_count: int
    distinct_count: int
    inferred_type: str
    semantic_pattern: Optional[str] = None
    confidence: float
    observed_min: Optional[float] = None
    observed_max: Optional[float] = None
    observed_min_length: Optional[int] = None
    observed_max_length: Optional[int] = None
    suggested_rule: Optional[RuleSpec] = None


class ProfileResponse(BaseModel):
    """Full dataset column profile map and suggested validation rules."""
    profiles: Dict[str, ColumnProfileResponse]
    suggested_rules: Dict[str, RuleSpec]


class RemediationSummaryResponse(BaseModel):
    """Partitioned clean and quarantined dataset export summary."""
    total_rows: int
    clean_rows_count: int
    quarantined_rows_count: int
    clean_csv: str
    quarantine_csv: str


class AuditResponse(BaseModel):
    """Complete audit evaluation report with profiles and active rules."""
    report: Dict[str, Any]
    profiles: Dict[str, ColumnProfileResponse]
    active_rules: Dict[str, RuleSpec]
    history_id: Optional[int] = None


class DemoResponse(BaseModel):
    """Pre-loaded demo evaluation of sample.csv."""
    report: Dict[str, Any]
    profiles: Dict[str, ColumnProfileResponse]
    suggested_rules: Dict[str, RuleSpec]
    remediation: RemediationSummaryResponse


class UserRegisterRequest(BaseModel):
    """User registration payload."""
    full_name: str = Field(..., min_length=1, max_length=120)
    email: str = Field(..., min_length=3, max_length=255)
    password: str = Field(..., min_length=6, max_length=128)


class UserLoginRequest(BaseModel):
    """User login payload."""
    email: str = Field(..., min_length=3, max_length=255)
    password: str = Field(..., min_length=1, max_length=128)


class UserResponse(BaseModel):
    """Public user profile representation."""
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: str
    is_verified: bool = False
    created_at: datetime


class AuthResponse(BaseModel):
    """JWT access token and authenticated user profile."""
    access_token: str
    token_type: str = "bearer"
    user: UserResponse
    requires_verification: bool = False


class RegisterPendingResponse(BaseModel):
    """Response returned when registration requires 6-digit email OTP verification."""
    requires_verification: bool = True
    email: str
    message: str


class VerifyOtpRequest(BaseModel):
    """Email + 6-digit OTP verification payload."""
    email: str = Field(..., min_length=3, max_length=255)
    otp: str = Field(..., min_length=6, max_length=6)


class ResendOtpRequest(BaseModel):
    """Resend OTP verification payload."""
    email: str = Field(..., min_length=3, max_length=255)


class AuditHistorySummaryResponse(BaseModel):
    """Lightweight metadata for a persisted user audit."""
    model_config = ConfigDict(from_attributes=True)

    id: int
    filename: str
    total_rows: int
    total_columns: int
    overall_score: float
    completeness_score: float
    validity_score: Optional[float] = None
    uniqueness_score: float
    total_issues: int
    created_at: datetime


class AuditHistoryDetailResponse(AuditHistorySummaryResponse):
    """Full persisted audit payload including serialized report and profiles."""
    report: Dict[str, Any]
    profiles: Dict[str, Any]
    active_rules: Dict[str, Any] = Field(default_factory=dict)


class AnomalyContributor(BaseModel):
    """Top contributing numeric column and its z-score deviation."""
    column: str
    z_score: float


class AnomalyRecordResponse(BaseModel):
    """Single flagged anomalous row returned by IsolationForest."""
    row_number: int
    anomaly_score: float
    row_preview: Dict[str, str]
    top_contributing_columns: List[AnomalyContributor]


class AnomalyResponse(BaseModel):
    """Unsupervised ML anomaly detection response."""
    status: str
    reason: Optional[str] = None
    model: str
    numeric_columns_used: List[str]
    rows_evaluated: int
    anomalies_detected: int
    anomaly_rate_pct: float
    anomalies: List[AnomalyRecordResponse]
