"""DataSentinel Dashboard Helpers

Pure, testable helper functions for Streamlit UI state management,
lightweight header extraction, and input validation.
"""

import csv
import html
import io
from pathlib import Path, PureWindowsPath
from typing import Any, Dict, List, MutableMapping, Optional, Tuple

from .loader import deduplicate_headers
from .rules import ColumnRule


MAX_UPLOAD_SIZE_BYTES: int = 25 * 1024 * 1024  # 25 MB


def validate_upload_size(file_size: int, max_bytes: int = MAX_UPLOAD_SIZE_BYTES) -> Optional[str]:
    """Validates uploaded file size against the maximum allowed byte threshold.

    Args:
        file_size: Size of the uploaded file in bytes.
        max_bytes: Maximum allowed byte size (default: 25 MB).

    Returns:
        User-friendly error message if exceeded or invalid, or None if valid.
    """
    if file_size < 0:
        return "Invalid file size: negative byte size."
    if file_size > max_bytes:
        size_mb = file_size / (1024 * 1024)
        limit_mb = max_bytes // (1024 * 1024)
        return (
            f"Uploaded file ({size_mb:.1f} MB) exceeds maximum allowed limit of {limit_mb} MB. "
            "Please upload a smaller dataset or filter your data before auditing."
        )
    return None


def neutralize_csv_formula(value: Any) -> str:
    """Neutralizes formula injection triggers for tabular display and CSV exports.

    If the string representation begins with '=', '+', '-', '@', '\\t', or '\\r',
    prepends a single quote (') to prevent spreadsheet formula/DDE execution.
    Preserves None as '—' and handles empty string cleanly.
    """
    if value is None:
        return "—"
    s = str(value)
    if not s:
        return ""
    if s[0] in ("=", "+", "-", "@", "\t", "\r"):
        return f"'{s}"
    return s


def sanitize_markdown_text(text: str) -> str:
    """Sanitizes untrusted text by escaping HTML entities and neutralizing Markdown syntax.

    Prevents HTML injection, Markdown link injection, and code span breakout.
    """
    if not text:
        return ""
    # 1. HTML escape (&, <, >, ", ')
    escaped = html.escape(str(text))
    # 2. Neutralize markdown backticks and square brackets
    return escaped.replace("`", "'").replace("[", "&#91;").replace("]", "&#93;")


RULE_WIDGET_PREFIXES = (
    "rule_type_",
    "rule_has_min_",
    "rule_min_val_",
    "rule_has_max_",
    "rule_max_val_",
    "rule_has_min_len_",
    "rule_min_len_",
    "rule_has_max_len_",
    "rule_max_len_",
)


def extract_column_names(file_bytes: bytes) -> List[str]:
    """Extracts deduplicated column names from CSV bytes without running a full audit.
    
    Args:
        file_bytes: Raw bytes of the CSV dataset.
        
    Returns:
        List of unique column names, or empty list if file has no valid headers.
    """
    if not file_bytes:
        return []

    try:
        text = file_bytes.decode("utf-8-sig", errors="replace")
        stream = io.StringIO(text)
        reader = csv.reader(stream)
        first_line = next(reader)
        raw_headers = [h.strip().lstrip("\ufeff") for h in first_line]
        if not raw_headers or all(h == "" for h in raw_headers):
            return []
        headers, _ = deduplicate_headers(raw_headers)
        return headers
    except (StopIteration, Exception):
        return []


def parse_rule_form_inputs(
    selected_col: str,
    rule_type: str,
    has_min: bool,
    min_val: Optional[float],
    has_max: bool,
    max_val: Optional[float],
    has_min_len: bool = False,
    min_len: Optional[int] = None,
    has_max_len: bool = False,
    max_len: Optional[int] = None,
) -> Tuple[Optional[ColumnRule], Optional[str]]:
    """Validates and parses UI rule form inputs into a ColumnRule.
    
    Args:
        selected_col: Target column name.
        rule_type: UI selectbox selection (e.g. 'Integer (int)', 'Decimal (float)', 'Text (str)').
        has_min: Whether numeric minimum checkbox is checked.
        min_val: Specified minimum value if has_min is True.
        has_max: Whether numeric maximum checkbox is checked.
        max_val: Specified maximum value if has_max is True.
        has_min_len: Whether minimum string length checkbox is checked.
        min_len: Specified minimum length if has_min_len is True.
        has_max_len: Whether maximum string length checkbox is checked.
        max_len: Specified maximum length if has_max_len is True.
        
    Returns:
        (ColumnRule, None) on success.
        (None, None) if rule is unconstrained (should be removed).
        (None, error_message) if input is contradictory or invalid.
    """
    parsed_type: Optional[str] = None
    if "Integer" in rule_type:
        parsed_type = "int"
    elif "Decimal" in rule_type:
        parsed_type = "float"
    elif "Text" in rule_type:
        parsed_type = "str"

    effective_min = min_val if (has_min and parsed_type != "str") else None
    effective_max = max_val if (has_max and parsed_type != "str") else None

    effective_min_len = None
    if has_min_len:
        if isinstance(min_len, bool) or not isinstance(min_len, int):
            return (
                None,
                f"Cannot save rule for '{selected_col}': Minimum length must be an integer, "
                f"found {type(min_len).__name__}.",
            )
        if parsed_type == "str":
            effective_min_len = min_len

    effective_max_len = None
    if has_max_len:
        if isinstance(max_len, bool) or not isinstance(max_len, int):
            return (
                None,
                f"Cannot save rule for '{selected_col}': Maximum length must be an integer, "
                f"found {type(max_len).__name__}.",
            )
        if parsed_type == "str":
            effective_max_len = max_len

    # If completely unconstrained, signal rule removal
    if (
        parsed_type is None
        and effective_min is None
        and effective_max is None
        and effective_min_len is None
        and effective_max_len is None
    ):
        return None, None

    # Validate min <= max if both are configured
    if effective_min is not None and effective_max is not None and effective_min > effective_max:
        return (
            None,
            f"Cannot save rule for '{selected_col}': Minimum value ({effective_min}) "
            f"cannot exceed maximum value ({effective_max}).",
        )

    # Validate min_len <= max_len if both are configured
    if effective_min_len is not None and effective_max_len is not None and effective_min_len > effective_max_len:
        return (
            None,
            f"Cannot save rule for '{selected_col}': Minimum length ({effective_min_len}) "
            f"cannot exceed maximum length ({effective_max_len}).",
        )

    try:
        rule = ColumnRule(
            column=selected_col,
            data_type=parsed_type,
            min_value=effective_min,
            max_value=effective_max,
            min_length=effective_min_len,
            max_length=effective_max_len,
        )
        return rule, None
    except (ValueError, TypeError) as e:
        return None, str(e)


def build_download_filename(display_name: str) -> str:
    """Builds a sanitized report download filename based on the dataset name."""
    clean_base = PureWindowsPath(display_name).stem if display_name else "dataset"
    clean_base = (clean_base or "dataset").replace(" ", "_")
    return f"datasentinel_report_{clean_base}.json"


def get_score_color(score: Optional[float], threshold: float = 80.0) -> str:
    """Returns a status hex color code based on quality score.

    Returns neutral gray (#6c757d) if score is None (e.g. unmeasured validity).
    """
    if score is None:
        return "#6c757d"  # Neutral gray
    if score >= threshold:
        return "#28a745"  # Green
    elif score >= 60.0:
        return "#ffc107"  # Amber
    return "#dc3545"      # Red


def clear_column_widget_state(session_state: MutableMapping[str, Any], col: str) -> None:
    """Clears cached widget keys for a specific column to reset widget state."""
    for prefix in RULE_WIDGET_PREFIXES:
        session_state.pop(f"{prefix}{col}", None)


def clear_all_rule_widget_states(session_state: MutableMapping[str, Any]) -> None:
    """Clears all column-scoped rule widget keys from session state."""
    keys_to_clear = [k for k in list(session_state.keys()) if any(k.startswith(p) for p in RULE_WIDGET_PREFIXES)]
    for k in keys_to_clear:
        session_state.pop(k, None)


def generate_dataset_profiles(
    file_bytes: bytes,
    confidence_threshold: float = 80.0,
) -> Dict[str, Any]:
    """Safely extracts columns and rows from CSV bytes and computes ColumnProfiles.

    Args:
        file_bytes: Raw bytes of the CSV file.
        confidence_threshold: Confidence threshold for numeric type inference.

    Returns:
        Dictionary mapping column names to their ColumnProfile.
    """
    if not file_bytes:
        return {}
    try:
        text = file_bytes.decode("utf-8-sig", errors="replace")
        stream = io.StringIO(text)
        reader = csv.reader(stream)
        first_line = next(reader)
        raw_headers = [h.strip().lstrip("\ufeff") for h in first_line]
        if not raw_headers or all(h == "" for h in raw_headers):
            return {}
        headers, _ = deduplicate_headers(raw_headers)
        rows = [row for row in reader if row and any(cell.strip() for cell in row)]
        from .profiler import profile_columns
        return profile_columns(headers, rows, confidence_threshold=confidence_threshold)
    except Exception:
        return {}


def generate_remediation_exports(
    file_bytes: bytes,
    rules: Dict[str, ColumnRule],
    neutralize_formulas: bool = True,
) -> Any:
    """Extracts rows and splits dataset into clean and quarantined CSVs.

    Args:
        file_bytes: Raw bytes of the CSV file.
        rules: Dictionary of active ColumnRules.
        neutralize_formulas: Whether to escape leading formula characters.

    Returns:
        RemediationResult containing counts and CSV strings.
    """
    from .remediator import RemediationResult, split_clean_and_quarantine
    if not file_bytes:
        return RemediationResult(0, 0, 0, "", "")
    try:
        text = file_bytes.decode("utf-8-sig", errors="replace")
        stream = io.StringIO(text)
        from .loader import load_csv_from_stream
        parsed = load_csv_from_stream(stream, file_path="<in-memory>")
        column_names = parsed.headers
        dict_rows = [dict(zip(column_names, row)) for _, row in parsed.rows]
        line_numbers = [line_no for line_no, _ in parsed.rows]
        return split_clean_and_quarantine(
            column_names=column_names,
            rows=dict_rows,
            rules=rules,
            line_numbers=line_numbers,
            neutralize_formulas=neutralize_formulas,
        )
    except Exception:
        return RemediationResult(0, 0, 0, "", "")
