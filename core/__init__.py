"""DataSentinel Core Package

A lightweight, reliable, and transparent data quality engine for tabular CSV data.
"""

from .models import (
    DEFAULT_MAX_ISSUES,
    ColumnSummary,
    DimensionScores,
    IssueCollector,
    QualityIssue,
    QualityReport,
    validate_max_issues,
)
from .rules import ColumnRule
from .loader import (
    SAFE_CSV_FIELD_SIZE_LIMIT,
    DataSentinelError,
    FileReadResult,
    deduplicate_headers,
    load_csv,
    load_csv_from_stream,
)
from .analyzer import DataSentinel
from .export import serialize_report, report_to_json
from .profiler import ColumnProfile, profile_columns, infer_rules_from_profiles
from .remediator import RemediationResult, split_clean_and_quarantine

__all__ = [
    "DataSentinel",
    "ColumnRule",
    "QualityReport",
    "DimensionScores",
    "ColumnSummary",
    "QualityIssue",
    "IssueCollector",
    "DEFAULT_MAX_ISSUES",
    "validate_max_issues",
    "load_csv",
    "load_csv_from_stream",
    "SAFE_CSV_FIELD_SIZE_LIMIT",
    "deduplicate_headers",
    "DataSentinelError",
    "FileReadResult",
    "serialize_report",
    "report_to_json",
    "ColumnProfile",
    "profile_columns",
    "infer_rules_from_profiles",
    "RemediationResult",
    "split_clean_and_quarantine",
]
