"""Unsupervised ML Anomaly Detection using scikit-learn IsolationForest."""

import csv
import io
import math
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from sklearn.ensemble import IsolationForest
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler

from core.loader import deduplicate_headers

MIN_NUMERIC_ROWS = 10
NUMERIC_PARSE_THRESHOLD = 0.80


def _try_finite_float(value: str) -> Optional[float]:
    """Parses string to a finite float, returning None for blanks, NaN, Inf, or text."""
    stripped = value.strip()
    if stripped == "":
        return None
    try:
        parsed = float(stripped)
    except (ValueError, TypeError):
        return None
    if not math.isfinite(parsed):
        return None
    return parsed


def detect_anomalies_from_csv_bytes(
    raw_bytes: bytes,
    contamination: float = 0.05,
    max_anomalies: int = 100,
) -> Dict[str, Any]:
    """Detects multivariate numeric anomalies in CSV bytes via IsolationForest.

    Args:
        raw_bytes: Raw UTF-8/UTF-8-SIG encoded CSV bytes.
        contamination: Expected proportion of outliers in [0.001, 0.5].
        max_anomalies: Maximum number of top-ranked anomaly records to return.

    Returns:
        Structured dictionary with status, model metadata, and ranked anomalies.
    """
    if not (0.001 <= contamination <= 0.5):
        raise ValueError("contamination must be between 0.001 and 0.5.")

    model_label = "IsolationForest (n_estimators=100)"
    text = raw_bytes.decode("utf-8-sig")
    reader = csv.reader(io.StringIO(text))

    try:
        first_row = next(reader)
    except StopIteration:
        return {
            "status": "skipped",
            "reason": "Dataset is empty.",
            "model": model_label,
            "numeric_columns_used": [],
            "rows_evaluated": 0,
            "anomalies_detected": 0,
            "anomaly_rate_pct": 0.0,
            "anomalies": [],
        }

    raw_headers = [h.strip().lstrip("\ufeff") for h in first_row]
    if not raw_headers or all(h == "" for h in raw_headers):
        return {
            "status": "skipped",
            "reason": "Dataset has no valid column headers.",
            "model": model_label,
            "numeric_columns_used": [],
            "rows_evaluated": 0,
            "anomalies_detected": 0,
            "anomaly_rate_pct": 0.0,
            "anomalies": [],
        }

    headers, _ = deduplicate_headers(raw_headers)
    num_cols = len(headers)

    # Collect non-blank data rows along with 1-based CSV line numbers
    data_rows: List[Tuple[int, List[str]]] = []
    for line_num, row in enumerate(reader, start=2):
        if not row or not any(cell.strip() for cell in row):
            continue
        padded = row[:num_cols] + [""] * max(0, num_cols - len(row))
        data_rows.append((line_num, padded))

    if len(data_rows) < MIN_NUMERIC_ROWS:
        return {
            "status": "skipped",
            "reason": (
                f"Dataset has only {len(data_rows)} data rows; "
                f"at least {MIN_NUMERIC_ROWS} numeric rows are required for IsolationForest."
            ),
            "model": model_label,
            "numeric_columns_used": [],
            "rows_evaluated": len(data_rows),
            "anomalies_detected": 0,
            "anomaly_rate_pct": 0.0,
            "anomalies": [],
        }

    # Identify numeric columns (>= 80% of non-blank values parse as finite floats)
    numeric_col_indices: List[int] = []
    numeric_col_names: List[str] = []
    parsed_columns: List[List[Optional[float]]] = []

    for col_idx, col_name in enumerate(headers):
        non_blank_total = 0
        valid_floats = 0
        col_floats: List[Optional[float]] = []

        for _, row_vals in data_rows:
            cell = row_vals[col_idx].strip()
            if cell == "":
                col_floats.append(None)
                continue
            non_blank_total += 1
            val = _try_finite_float(cell)
            if val is not None:
                valid_floats += 1
            col_floats.append(val)

        if non_blank_total > 0 and (valid_floats / non_blank_total) >= NUMERIC_PARSE_THRESHOLD:
            numeric_col_indices.append(col_idx)
            numeric_col_names.append(col_name)
            parsed_columns.append(col_floats)

    if not numeric_col_names:
        return {
            "status": "skipped",
            "reason": "No numeric columns (>=80% finite float values) found in dataset.",
            "model": model_label,
            "numeric_columns_used": [],
            "rows_evaluated": len(data_rows),
            "anomalies_detected": 0,
            "anomaly_rate_pct": 0.0,
            "anomalies": [],
        }

    # Build numeric matrix and keep rows that have at least one valid numeric value
    raw_matrix = np.array(
        [
            [
                np.nan if parsed_columns[j][i] is None else parsed_columns[j][i]
                for j in range(len(numeric_col_names))
            ]
            for i in range(len(data_rows))
        ],
        dtype=np.float64,
    )

    valid_row_mask = ~np.all(np.isnan(raw_matrix), axis=1)
    valid_indices = np.flatnonzero(valid_row_mask)

    if len(valid_indices) < MIN_NUMERIC_ROWS:
        return {
            "status": "skipped",
            "reason": (
                f"Only {len(valid_indices)} rows contain valid numeric values; "
                f"at least {MIN_NUMERIC_ROWS} rows are required."
            ),
            "model": model_label,
            "numeric_columns_used": numeric_col_names,
            "rows_evaluated": int(len(valid_indices)),
            "anomalies_detected": 0,
            "anomaly_rate_pct": 0.0,
            "anomalies": [],
        }

    X_valid = raw_matrix[valid_indices]

    # Median-impute missing numeric cells, then standardize
    imputer = SimpleImputer(strategy="median")
    X_imputed = imputer.fit_transform(X_valid)

    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X_imputed)

    # Fit IsolationForest
    clf = IsolationForest(
        contamination=contamination,
        random_state=42,
        n_estimators=100,
    )
    preds = clf.fit_predict(X_scaled)
    scores = clf.decision_function(X_scaled)

    outlier_local_indices = np.flatnonzero(preds == -1)
    anomalies_detected = int(len(outlier_local_indices))
    rows_evaluated = int(len(valid_indices))
    anomaly_rate_pct = round((anomalies_detected / rows_evaluated) * 100.0, 2)

    # Sort outliers by most anomalous (lowest decision_function score first)
    sorted_outlier_indices = sorted(
        outlier_local_indices,
        key=lambda local_idx: float(scores[local_idx]),
    )[:max_anomalies]

    anomalies: List[Dict[str, Any]] = []
    for local_idx in sorted_outlier_indices:
        orig_idx = int(valid_indices[local_idx])
        line_num, row_vals = data_rows[orig_idx]

        # Build compact row preview
        row_preview: Dict[str, str] = {}
        for h, val in zip(headers, row_vals):
            row_preview[h] = val if len(val) <= 80 else val[:77] + "..."

        # Rank numeric columns by absolute z-score deviation
        z_devs = [
            (numeric_col_names[j], float(X_scaled[local_idx, j]))
            for j in range(len(numeric_col_names))
        ]
        z_devs.sort(key=lambda item: abs(item[1]), reverse=True)
        top_contributors = [
            {"column": col, "z_score": round(z, 2)}
            for col, z in z_devs[:3]
        ]

        anomalies.append(
            {
                "row_number": line_num,
                "anomaly_score": round(float(scores[local_idx]), 4),
                "row_preview": row_preview,
                "top_contributing_columns": top_contributors,
            }
        )

    return {
        "status": "completed",
        "reason": None,
        "model": model_label,
        "numeric_columns_used": numeric_col_names,
        "rows_evaluated": rows_evaluated,
        "anomalies_detected": anomalies_detected,
        "anomaly_rate_pct": anomaly_rate_pct,
        "anomalies": anomalies,
    }
