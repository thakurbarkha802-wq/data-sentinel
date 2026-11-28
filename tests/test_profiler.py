"""Unit tests for DataSentinel Smart Data Profiler and Auto-Rule Inference
"""

import time
import unittest

from core.dashboard_helpers import generate_dataset_profiles
from core.profiler import (
    ColumnProfile,
    infer_rules_from_profiles,
    profile_columns,
)
from core.rules import ColumnRule


class TestSmartProfiler(unittest.TestCase):
    """Tests data profiling, type inference, semantic patterns, and auto-rule suggestion."""

    def test_integer_column_profiling(self):
        """Clean integer columns infer 'int' type and suggest bounded numeric rules."""
        cols = ["age"]
        rows = [{"age": "25"}, {"age": "30"}, {"age": "18"}, {"age": "65"}]
        profiles = profile_columns(cols, rows)

        self.assertIn("age", profiles)
        prof = profiles["age"]
        self.assertEqual(prof.inferred_type, "int")
        self.assertEqual(prof.confidence, 100.0)
        self.assertEqual(prof.non_blank_count, 4)
        self.assertEqual(prof.distinct_count, 4)
        self.assertEqual(prof.observed_min, 18.0)
        self.assertEqual(prof.observed_max, 65.0)

        # Suggested rule
        self.assertIsNotNone(prof.suggested_rule)
        rule = prof.suggested_rule
        self.assertEqual(rule.data_type, "int")
        self.assertEqual(rule.min_value, 18)
        self.assertEqual(rule.max_value, 65)
        self.assertTrue(rule.is_constrained)

    def test_float_column_profiling(self):
        """Decimal columns infer 'float' type and suggest bounded numeric rules."""
        cols = ["price"]
        rows = [{"price": "19.99"}, {"price": "5.50"}, {"price": "99.00"}, {"price": "12.75"}]
        profiles = profile_columns(cols, rows)

        prof = profiles["price"]
        self.assertEqual(prof.inferred_type, "float")
        self.assertEqual(prof.confidence, 100.0)
        self.assertEqual(prof.observed_min, 5.50)
        self.assertEqual(prof.observed_max, 99.00)

        rule = prof.suggested_rule
        self.assertIsNotNone(rule)
        self.assertEqual(rule.data_type, "float")
        self.assertEqual(rule.min_value, 5.50)
        self.assertEqual(rule.max_value, 99.00)
        self.assertTrue(rule.is_constrained)

    def test_variable_length_string_column_no_unconstrained_rule(self):
        """Variable-length strings infer 'str' but generate NO unconstrained rules (F-2.1/F-2.2)."""
        cols = ["name"]
        rows = [{"name": "Alice"}, {"name": "Bob"}, {"name": "Christopher"}, {"name": "Diana"}]
        profiles = profile_columns(cols, rows)

        prof = profiles["name"]
        self.assertEqual(prof.inferred_type, "str")
        self.assertEqual(prof.observed_min_length, 3)
        self.assertEqual(prof.observed_max_length, 11)
        # Never generate unconstrained string rules without bounds
        self.assertIsNone(prof.suggested_rule)

    def test_fixed_length_string_column_suggests_length_rule(self):
        """Fixed-width string columns (min_len == max_len) suggest exact length rules."""
        cols = ["country_code"]
        rows = [{"country_code": "US"}, {"country_code": "CA"}, {"country_code": "GB"}, {"country_code": "FR"}]
        profiles = profile_columns(cols, rows)

        prof = profiles["country_code"]
        self.assertEqual(prof.inferred_type, "str")
        self.assertEqual(prof.observed_min_length, 2)
        self.assertEqual(prof.observed_max_length, 2)

        rule = prof.suggested_rule
        self.assertIsNotNone(rule)
        self.assertEqual(rule.data_type, "str")
        self.assertEqual(rule.min_length, 2)
        self.assertEqual(rule.max_length, 2)
        self.assertTrue(rule.is_constrained)

    def test_empty_column_profiling(self):
        """All-blank or null columns infer 'empty' type with zero rules suggested."""
        cols = ["notes"]
        rows = [{"notes": ""}, {"notes": "   "}, {"notes": None}]
        profiles = profile_columns(cols, rows)

        prof = profiles["notes"]
        self.assertEqual(prof.inferred_type, "empty")
        self.assertEqual(prof.non_blank_count, 0)
        self.assertEqual(prof.distinct_count, 0)
        self.assertIsNone(prof.suggested_rule)

    def test_single_row_dataset_does_not_suggest_numeric_bounds(self):
        """Datasets with fewer than 2 non-blank records do not suggest numeric bounds."""
        cols = ["count"]
        rows = [{"count": "42"}]
        profiles = profile_columns(cols, rows)

        prof = profiles["count"]
        self.assertEqual(prof.inferred_type, "int")
        self.assertEqual(prof.non_blank_count, 1)
        # Should not suggest rules when non_blank_count < 2
        self.assertIsNone(prof.suggested_rule)

    def test_email_semantic_pattern_detection(self):
        """Valid email addresses detect 'email' semantic pattern."""
        cols = ["contact"]
        rows = [
            {"contact": "alice@example.com"},
            {"contact": "bob.smith@company.org"},
            {"contact": "dev-user@domain.co.in"},
        ]
        profiles = profile_columns(cols, rows)
        self.assertEqual(profiles["contact"].semantic_pattern, "email")

    def test_iso_date_semantic_pattern_and_rule(self):
        """ISO YYYY-MM-DD dates detect 'iso_date' pattern and suggest exact 10-char length rule."""
        cols = ["signup_date"]
        rows = [
            {"signup_date": "2026-01-15"},
            {"signup_date": "2026-06-30"},
            {"signup_date": "2026-11-28"},
        ]
        profiles = profile_columns(cols, rows)

        prof = profiles["signup_date"]
        self.assertEqual(prof.semantic_pattern, "iso_date")
        self.assertIsNotNone(prof.suggested_rule)
        self.assertEqual(prof.suggested_rule.min_length, 10)
        self.assertEqual(prof.suggested_rule.max_length, 10)

    def test_boolean_flag_semantic_pattern(self):
        """Boolean flag columns detect 'boolean_flag' pattern."""
        cols = ["is_active"]
        rows = [{"is_active": "true"}, {"is_active": "false"}, {"is_active": "yes"}, {"is_active": "no"}]
        profiles = profile_columns(cols, rows)
        self.assertEqual(profiles["is_active"].semantic_pattern, "boolean_flag")

    def test_categorical_semantic_pattern(self):
        """Low-cardinality string columns detect 'categorical' pattern."""
        cols = ["tier"]
        rows = [{"tier": "Gold" if i % 2 == 0 else "Silver"} for i in range(10)]
        profiles = profile_columns(cols, rows)
        self.assertEqual(profiles["tier"].semantic_pattern, "categorical")

    def test_redos_safety_on_giant_inputs(self):
        """Ensures semantic pattern detection on huge inputs executes in linear time without regex hang."""
        giant_string = "a" * 100000 + "@" + "b" * 100000
        cols = ["payload"]
        rows = [{"payload": giant_string}]

        start_time = time.perf_counter()
        profiles = profile_columns(cols, rows)
        elapsed = time.perf_counter() - start_time

        # Bounded length check must bypass regex in milliseconds
        self.assertLess(elapsed, 0.5, "ReDoS check took longer than 500ms on 200,000 char string")
        self.assertIsNone(profiles["payload"].semantic_pattern)

    def test_confidence_threshold_behavior(self):
        """Dirty columns below confidence threshold fall back to 'str' and avoid false numeric rules."""
        # 70% integers, 30% text
        cols = ["mixed"]
        rows = [{"mixed": "10"}, {"mixed": "20"}, {"mixed": "30"}, {"mixed": "40"},
                {"mixed": "50"}, {"mixed": "60"}, {"mixed": "70"}, {"mixed": "err"},
                {"mixed": "bad"}, {"mixed": "null_text"}]

        # Default threshold: 80% -> Should infer 'str' to protect validity
        prof_default = profile_columns(cols, rows, confidence_threshold=80.0)["mixed"]
        self.assertEqual(prof_default.inferred_type, "str")
        self.assertIsNone(prof_default.suggested_rule)

        # Relaxed threshold: 60% -> Infers 'int'
        prof_relaxed = profile_columns(cols, rows, confidence_threshold=60.0)["mixed"]
        self.assertEqual(prof_relaxed.inferred_type, "int")

    def test_infer_rules_from_profiles(self):
        """infer_rules_from_profiles returns only constrained rules and excludes unconstrained columns."""
        cols = ["age", "name", "code"]
        rows = [
            {"age": "20", "name": "Alice", "code": "US"},
            {"age": "40", "name": "Bob", "code": "CA"},
        ]
        profiles = profile_columns(cols, rows)
        inferred = infer_rules_from_profiles(profiles)

        self.assertIn("age", inferred)
        self.assertIn("code", inferred)
        self.assertNotIn("name", inferred)  # name has no suggested rule
        for rule in inferred.values():
            self.assertTrue(rule.is_constrained)

    def test_generate_dataset_profiles_from_bytes(self):
        """generate_dataset_profiles helper accurately profiles raw CSV bytes."""
        rows_csv = "\n".join([f"SKU-{i},{i * 10},{'active' if i % 2 == 0 else 'inactive'}" for i in range(1, 11)])
        csv_bytes = f"sku,qty,status\n{rows_csv}\n".encode("utf-8")
        profiles = generate_dataset_profiles(csv_bytes)

        self.assertEqual(len(profiles), 3)
        self.assertEqual(profiles["sku"].inferred_type, "str")
        self.assertEqual(profiles["qty"].inferred_type, "int")
        self.assertEqual(profiles["status"].semantic_pattern, "categorical")

    def test_generate_dataset_profiles_empty_bytes(self):
        """generate_dataset_profiles safely returns empty dict for empty or invalid bytes."""
        self.assertEqual(generate_dataset_profiles(b""), {})
        self.assertEqual(generate_dataset_profiles(b"   \n\n"), {})


if __name__ == "__main__":
    unittest.main()
