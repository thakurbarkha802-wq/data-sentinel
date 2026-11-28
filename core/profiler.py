"""DataSentinel Zero-Config Smart Data Profiler

Profiles tabular CSV data to infer data types, detect semantic patterns,
and auto-suggest constrained validation rules with linear-time (ReDoS-safe) regexes.
"""

from dataclasses import dataclass
import math
import re
from typing import Any, Dict, List, Optional, Tuple, Union

from .rules import ColumnRule

# Linear-time, non-backtracking regex patterns with bounded length checks
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
ISO_DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")
MAX_EMAIL_LENGTH: int = 254  # RFC 5321 length bound
MAX_DATE_LENGTH: int = 10

BOOLEAN_STRINGS = frozenset({
    "true", "false", "0", "1", "yes", "no", "y", "n", "t", "f"
})


@dataclass
class ColumnProfile:
    """Statistical profile and rule recommendations for an individual column."""
    column: str
    non_blank_count: int = 0
    distinct_count: int = 0
    inferred_type: str = "empty"  # "int", "float", "str", or "empty"
    semantic_pattern: Optional[str] = None  # "email", "iso_date", "boolean_flag", "categorical", or None
    confidence: float = 0.0  # 0.0 - 100.0
    observed_min: Optional[float] = None
    observed_max: Optional[float] = None
    observed_min_length: Optional[int] = None
    observed_max_length: Optional[int] = None
    suggested_rule: Optional[ColumnRule] = None

    def to_dict(self) -> Dict[str, Any]:
        """Serializes profile to a dictionary."""
        return {
            "column": self.column,
            "non_blank_count": self.non_blank_count,
            "distinct_count": self.distinct_count,
            "inferred_type": self.inferred_type,
            "semantic_pattern": self.semantic_pattern,
            "confidence": self.confidence,
            "observed_min": self.observed_min,
            "observed_max": self.observed_max,
            "observed_min_length": self.observed_min_length,
            "observed_max_length": self.observed_max_length,
            "suggested_rule": self.suggested_rule.describe() if self.suggested_rule else None,
        }


def _try_parse_int(val: str) -> Optional[int]:
    """Attempts to parse string as an integer, rejecting booleans, floats, and non-numeric strings."""
    try:
        return int(val)
    except (ValueError, TypeError):
        return None


def _try_parse_float(val: str) -> Optional[float]:
    """Attempts to parse string as a finite float, rejecting NaN and Inf."""
    try:
        f = float(val)
        if math.isnan(f) or math.isinf(f):
            return None
        return f
    except (ValueError, TypeError):
        return None


def profile_columns(
    column_names: List[str],
    rows: Union[List[Dict[str, Any]], List[List[Any]], List[Tuple[Any, ...]]],
    confidence_threshold: float = 80.0,
) -> Dict[str, ColumnProfile]:
    """Profiles columns to infer data types, semantic patterns, and suggested rules.

    Args:
        column_names: List of column names in the dataset.
        rows: Tabular rows as a list of dictionaries or list of lists/tuples.
        confidence_threshold: Percentage (0-100) of clean parses required to infer numeric types.

    Returns:
        Dictionary mapping column name to its ColumnProfile.
    """
    profiles: Dict[str, ColumnProfile] = {}
    if not column_names:
        return profiles

    # Extract non-blank string values per column
    col_values: Dict[str, List[str]] = {col: [] for col in column_names}

    for row in rows:
        if isinstance(row, dict):
            for col in column_names:
                v = row.get(col)
                if v is not None:
                    s = str(v).strip()
                    if s != "":
                        col_values[col].append(s)
        elif isinstance(row, (list, tuple)):
            # If row is a tuple of (line_num, val_list)
            if len(row) == 2 and isinstance(row[0], int) and isinstance(row[1], (list, tuple)):
                vals = row[1]
            else:
                vals = row
            for idx, col in enumerate(column_names):
                if idx < len(vals):
                    v = vals[idx]
                    if v is not None:
                        s = str(v).strip()
                        if s != "":
                            col_values[col].append(s)

    for col in column_names:
        values = col_values[col]
        non_blank_count = len(values)
        distinct_count = len(set(values))

        if non_blank_count == 0:
            profiles[col] = ColumnProfile(
                column=col,
                non_blank_count=0,
                distinct_count=0,
                inferred_type="empty",
                confidence=100.0,
            )
            continue

        # 1. Type inference
        parsed_ints = []
        for v in values:
            parsed = _try_parse_int(v)
            if parsed is not None:
                parsed_ints.append(parsed)

        parsed_floats = []
        for v in values:
            parsed = _try_parse_float(v)
            if parsed is not None:
                parsed_floats.append(parsed)

        int_ratio = (len(parsed_ints) / non_blank_count) * 100.0
        float_ratio = (len(parsed_floats) / non_blank_count) * 100.0

        lengths = [len(v) for v in values]
        min_length = min(lengths)
        max_length = max(lengths)

        inferred_type = "str"
        confidence = 100.0
        obs_min: Optional[float] = None
        obs_max: Optional[float] = None
        suggested_rule: Optional[ColumnRule] = None
        semantic_pattern: Optional[str] = None

        if int_ratio >= confidence_threshold:
            inferred_type = "int"
            confidence = round(int_ratio, 2)
            obs_min = float(min(parsed_ints))
            obs_max = float(max(parsed_ints))
            if non_blank_count >= 2:
                suggested_rule = ColumnRule(
                    column=col,
                    data_type="int",
                    min_value=int(obs_min),
                    max_value=int(obs_max),
                )
        elif float_ratio >= confidence_threshold:
            inferred_type = "float"
            confidence = round(float_ratio, 2)
            obs_min = float(min(parsed_floats))
            obs_max = float(max(parsed_floats))
            if non_blank_count >= 2:
                suggested_rule = ColumnRule(
                    column=col,
                    data_type="float",
                    min_value=obs_min,
                    max_value=obs_max,
                )
        else:
            inferred_type = "str"
            # Confidence is proportion of non-numeric values
            str_ratio = ((non_blank_count - max(len(parsed_ints), len(parsed_floats))) / non_blank_count) * 100.0
            confidence = round(max(50.0, str_ratio), 2)

            # Check semantic patterns for string columns with ReDoS-safe bounds
            email_matches = sum(1 for v in values if len(v) <= MAX_EMAIL_LENGTH and EMAIL_PATTERN.match(v))
            date_matches = sum(1 for v in values if len(v) == MAX_DATE_LENGTH and ISO_DATE_PATTERN.match(v))
            bool_matches = sum(1 for v in values if v.lower() in BOOLEAN_STRINGS)

            if (email_matches / non_blank_count) >= 0.8:
                semantic_pattern = "email"
            elif (date_matches / non_blank_count) >= 0.8:
                semantic_pattern = "iso_date"
            elif (bool_matches / non_blank_count) >= 0.8:
                semantic_pattern = "boolean_flag"
            elif non_blank_count >= 5 and (distinct_count / non_blank_count) <= 0.2 and distinct_count <= 10:
                semantic_pattern = "categorical"

            # Suggested rule for strings: only when tight/fixed length bounds (min == max > 0)
            if min_length == max_length and min_length > 0:
                suggested_rule = ColumnRule(
                    column=col,
                    data_type="str",
                    min_length=min_length,
                    max_length=max_length,
                )

        profiles[col] = ColumnProfile(
            column=col,
            non_blank_count=non_blank_count,
            distinct_count=distinct_count,
            inferred_type=inferred_type,
            semantic_pattern=semantic_pattern,
            confidence=confidence,
            observed_min=obs_min,
            observed_max=obs_max,
            observed_min_length=min_length,
            observed_max_length=max_length,
            suggested_rule=suggested_rule,
        )

    return profiles


def infer_rules_from_profiles(profiles: Dict[str, ColumnProfile]) -> Dict[str, ColumnRule]:
    """Extracts constrained ColumnRules from a dictionary of ColumnProfiles.

    Returns:
        Dictionary mapping column names to their inferred ColumnRule.
        Columns without suggested rules are excluded.
    """
    return {
        col: prof.suggested_rule
        for col, prof in profiles.items()
        if prof.suggested_rule is not None
    }
