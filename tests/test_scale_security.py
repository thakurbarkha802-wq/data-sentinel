"""Tests for Phase 5: 100 MB chunked upload guard, per-IP rate limiting, and security headers."""

import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient

from api.main import app
from api.rate_limit import rate_limiter


class TestScaleAndSecurity(unittest.TestCase):
    """Test suite for security headers, rate limiting, and chunked upload limits."""

    def setUp(self):
        self.client = TestClient(app)
        rate_limiter.reset()

    def tearDown(self):
        rate_limiter.reset()

    def test_security_headers_attached_on_health(self):
        """GET /api/v1/health includes defensive HTTP security headers."""
        response = self.client.get("/api/v1/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers.get("x-content-type-options"), "nosniff")
        self.assertEqual(response.headers.get("x-frame-options"), "DENY")
        self.assertEqual(
            response.headers.get("referrer-policy"),
            "strict-origin-when-cross-origin",
        )

    def test_rate_limiter_returns_429_with_retry_after(self):
        """Heavy POST endpoints enforce per-IP rate limits with HTTP 429 and Retry-After."""
        csv_bytes = b"id,val\n1,10\n2,20\n"
        original_limit = rate_limiter.max_requests
        try:
            rate_limiter.max_requests = 3
            rate_limiter.reset()

            for _ in range(3):
                resp = self.client.post(
                    "/api/v1/profile",
                    files={"file": ("small.csv", csv_bytes, "text/csv")},
                )
                self.assertEqual(resp.status_code, 200)

            blocked = self.client.post(
                "/api/v1/profile",
                files={"file": ("small.csv", csv_bytes, "text/csv")},
            )
            self.assertEqual(blocked.status_code, 429)
            self.assertIn("Rate limit exceeded", blocked.json()["detail"])
            self.assertIsNotNone(blocked.headers.get("retry-after"))
            self.assertGreaterEqual(int(blocked.headers["retry-after"]), 1)
        finally:
            rate_limiter.max_requests = original_limit
            rate_limiter.reset()

    def test_chunked_upload_guard_rejects_oversized_payload(self):
        """Chunked upload reader rejects payloads exceeding MAX_UPLOAD_BYTES with 413."""
        with patch("api.main.MAX_UPLOAD_BYTES", 1024):
            oversized = b"a,b\n" + (b"1,2\n" * 400)  # > 1024 bytes
            resp = self.client.post(
                "/api/v1/remediate",
                files={"file": ("large.csv", oversized, "text/csv")},
            )
            self.assertEqual(resp.status_code, 413)
            self.assertEqual(
                resp.json()["detail"],
                "File too large. Maximum allowed size is 15 MB.",
            )


if __name__ == "__main__":
    unittest.main()
