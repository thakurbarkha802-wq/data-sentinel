"""Tests for Unsupervised ML Anomaly Detection (IsolationForest) endpoint."""

import unittest
from fastapi.testclient import TestClient

from api.main import app


class TestMLAnomalyDetection(unittest.TestCase):
    """Test suite for POST /api/v1/anomalies."""

    def setUp(self):
        self.client = TestClient(app)

    def test_anomalies_completed_with_injected_outliers(self):
        """POST /api/v1/anomalies detects clear outliers in a 100-row numeric CSV."""
        lines = ["id,amount,quantity"]
        for i in range(1, 99):
            lines.append(f"{i},{100 + (i % 10)},{5 + (i % 3)}")
        # Inject 2 extreme multivariate outliers
        lines.append("99,999999.0,5000")
        lines.append("100,888888.0,4500")
        csv_bytes = ("\n".join(lines) + "\n").encode("utf-8")

        response = self.client.post(
            "/api/v1/anomalies",
            files={"file": ("metrics.csv", csv_bytes, "text/csv")},
            data={"contamination": "0.05"},
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()

        self.assertEqual(data["status"], "completed")
        self.assertEqual(data["rows_evaluated"], 100)
        self.assertGreaterEqual(data["anomalies_detected"], 2)
        self.assertIn("amount", data["numeric_columns_used"])
        self.assertIn("quantity", data["numeric_columns_used"])

        # Top flagged rows should include our injected outliers (lines 100 and 101)
        flagged_rows = {item["row_number"] for item in data["anomalies"]}
        self.assertTrue(100 in flagged_rows or 101 in flagged_rows)
        self.assertGreater(len(data["anomalies"][0]["top_contributing_columns"]), 0)

    def test_anomalies_skipped_for_small_dataset(self):
        """POST /api/v1/anomalies returns status='skipped' cleanly for <10 rows."""
        csv_bytes = b"id,val\n1,10\n2,20\n3,30\n4,40\n5,50\n"
        response = self.client.post(
            "/api/v1/anomalies",
            files={"file": ("tiny.csv", csv_bytes, "text/csv")},
            data={"contamination": "0.05"},
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["status"], "skipped")
        self.assertEqual(data["anomalies_detected"], 0)
        self.assertEqual(data["anomalies"], [])
        self.assertIn("10", data["reason"])

    def test_anomalies_invalid_contamination_returns_400(self):
        """POST /api/v1/anomalies rejects out-of-bounds contamination with HTTP 400."""
        csv_bytes = b"id,val\n1,10\n2,20\n"
        for bad_val in ("0.9", "-0.1"):
            response = self.client.post(
                "/api/v1/anomalies",
                files={"file": ("data.csv", csv_bytes, "text/csv")},
                data={"contamination": bad_val},
            )
            self.assertEqual(response.status_code, 400)
            self.assertIn("contamination", response.json()["detail"])


if __name__ == "__main__":
    unittest.main()
