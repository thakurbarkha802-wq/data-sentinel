"""DataSentinel Core Models

Defines structured dataclasses for issues, column summaries, dimension scores,
and comprehensive quality reports.
"""

from dataclasses import dataclass, field
from typing import Any, Optional


DEFAULT_MAX_ISSUES: int = 1000


def validate_max_issues(max_issues: Any) -> Optional[int]:
    """Validates the max_issues configuration parameter.

    Accepts:
        - Non-negative integers (>= 0)
        - None (unlimited retention)

    Rejects:
        - Booleans (bool is a subclass of int in Python)
        - Non-integers (float, str, etc.) -> TypeError
        - Negative integers (< 0) -> ValueError
    """
    if max_issues is None:
        return None
    if isinstance(max_issues, bool) or not isinstance(max_issues, int):
        raise TypeError(
            f"max_issues must be an integer or None, found {type(max_issues).__name__}: {max_issues!r}"
        )
    if max_issues < 0:
        raise ValueError(f"max_issues must be a non-negative integer (>= 0), found {max_issues}")
    return max_issues


class IssueCollector:
    """Collects and bounds QualityIssue instances while preserving exact total counts."""

    def __init__(
        self,
        max_issues: Optional[int] = DEFAULT_MAX_ISSUES,
        initial_issues: Optional[list["QualityIssue"]] = None,
        initial_total_count: Optional[int] = None,
        initial_truncated: bool = False,
    ):
        self.max_issues: Optional[int] = validate_max_issues(max_issues)
        self.retained_issues: list[QualityIssue] = []
        self.total_issues_count: int = 0
        self.issues_truncated: bool = False

        if initial_issues:
            for issue in initial_issues:
                if self.max_issues is None or len(self.retained_issues) < self.max_issues:
                    self.retained_issues.append(issue)
                else:
                    self.issues_truncated = True

        if initial_total_count is not None:
            self.total_issues_count = initial_total_count
        else:
            self.total_issues_count = len(initial_issues) if initial_issues else 0

        if initial_truncated:
            self.issues_truncated = True
        elif self.max_issues is not None and self.total_issues_count > self.max_issues:
            self.issues_truncated = True

    def add_issue(self, issue: "QualityIssue") -> None:
        """Records a quality issue, bounding memory retention while preserving exact counts."""
        self.total_issues_count += 1
        if self.max_issues is None or len(self.retained_issues) < self.max_issues:
            self.retained_issues.append(issue)
        else:
            self.issues_truncated = True


@dataclass
class QualityIssue:
    """Represents a single data quality finding."""
    issue_type: str  # "missing_value", "invalid_type", "range_violation", "duplicate_row", "malformed_row", "schema_warning"
    message: str
    row_number: Optional[int] = None  # 1-indexed CSV line number (header is line 1, data starts line 2)
    column: Optional[str] = None
    value: Any = None

    def to_dict(self) -> dict[str, Any]:
        val = self.value
        if val is not None and not isinstance(val, (dict, list, int, float, bool, str)):
            val = str(val)
        return {
            "issue_type": self.issue_type,
            "message": self.message,
            "row_number": self.row_number,
            "column": self.column,
            "value": val,
        }


@dataclass
class ColumnSummary:
    """Summary metrics for an individual column."""
    name: str
    total_cells: int = 0
    missing_count: int = 0
    invalid_count: int = 0
    rule_description: Optional[str] = None

    @property
    def completeness_score(self) -> float:
        if self.total_cells == 0:
            return 0.0
        score = ((self.total_cells - self.missing_count) / self.total_cells) * 100
        return max(0.0, min(100.0, round(score, 2)))

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "total_cells": self.total_cells,
            "missing_count": self.missing_count,
            "invalid_count": self.invalid_count,
            "completeness_score": self.completeness_score,
            "rule_description": self.rule_description,
        }


@dataclass
class DimensionScores:
    """Transparent quality dimension scores (0.0 - 100.0) and weighted overall score.

    validity is Optional[float]; when no constrained validation rules are evaluated,
    validity is None and overall score dynamically reweights measured dimensions.
    """
    completeness: float = 0.0
    validity: Optional[float] = None
    uniqueness: float = 0.0
    overall: float = 0.0
    validity_evaluated: bool = False
    evaluated_cells_count: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "completeness": self.completeness,
            "validity": self.validity,
            "uniqueness": self.uniqueness,
            "overall": self.overall,
            "validity_evaluated": self.validity_evaluated,
            "evaluated_cells_count": self.evaluated_cells_count,
        }


@dataclass
class QualityReport:
    """Comprehensive quality evaluation report for a dataset."""
    file_path: str
    total_rows: int = 0
    total_columns: int = 0
    column_names: list[str] = field(default_factory=list)
    duplicate_rows_count: int = 0
    duplicate_row_numbers: list[int] = field(default_factory=list)
    missing_values_count: int = 0
    invalid_values_count: int = 0
    scores: DimensionScores = field(default_factory=DimensionScores)
    column_summaries: dict[str, ColumnSummary] = field(default_factory=dict)
    issues: list[QualityIssue] = field(default_factory=list)
    total_issues_count: Optional[int] = None
    issues_truncated: bool = False
    max_issues: Optional[int] = DEFAULT_MAX_ISSUES

    def __post_init__(self) -> None:
        self.max_issues = validate_max_issues(self.max_issues)
        if self.total_issues_count is None:
            self.total_issues_count = len(self.issues)
        if self.max_issues is not None and len(self.issues) > self.max_issues:
            self.issues = self.issues[:self.max_issues]
            self.issues_truncated = True
        elif not self.issues_truncated and self.max_issues is not None and self.total_issues_count > self.max_issues:
            self.issues_truncated = True

    def to_dict(self) -> dict[str, Any]:
        return {
            "file_path": self.file_path,
            "total_rows": self.total_rows,
            "total_columns": self.total_columns,
            "column_names": self.column_names,
            "duplicate_rows_count": self.duplicate_rows_count,
            "duplicate_row_numbers": self.duplicate_row_numbers,
            "missing_values_count": self.missing_values_count,
            "invalid_values_count": self.invalid_values_count,
            "scores": self.scores.to_dict(),
            "columns": {k: v.to_dict() for k, v in self.column_summaries.items()},
            "total_issues_count": self.total_issues_count,
            "issues_truncated": self.issues_truncated,
            "max_issues": self.max_issues,
            "issues": [issue.to_dict() for issue in self.issues],
        }
