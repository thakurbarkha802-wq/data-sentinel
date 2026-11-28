"""Thread-safe in-memory sliding-window per-IP rate limiter."""

from collections import deque
import math
import os
import threading
import time
from typing import Deque, Dict, Optional, Tuple

from fastapi import HTTPException, Request, status


def _default_rate_limit() -> int:
    raw = os.getenv("DATASENTINEL_RATE_LIMIT_PER_MIN", "60")
    try:
        val = int(raw)
        return val if val > 0 else 60
    except ValueError:
        return 60


class SlidingWindowRateLimiter:
    """In-memory thread-safe sliding-window rate limiter keyed by client IP."""

    def __init__(self, max_requests: Optional[int] = None, window_seconds: int = 60) -> None:
        self.max_requests: int = max_requests if max_requests is not None else _default_rate_limit()
        self.window_seconds: int = window_seconds
        self._lock = threading.Lock()
        self._requests: Dict[str, Deque[float]] = {}

    def is_allowed(self, client_ip: str) -> Tuple[bool, int]:
        """Checks whether a request from client_ip is allowed.

        Returns:
            Tuple of (allowed, retry_after_seconds).
        """
        now = time.monotonic()
        cutoff = now - self.window_seconds

        with self._lock:
            timestamps = self._requests.get(client_ip)
            if timestamps is None:
                timestamps = deque()
                self._requests[client_ip] = timestamps

            while timestamps and timestamps[0] <= cutoff:
                timestamps.popleft()

            if len(timestamps) >= self.max_requests:
                oldest = timestamps[0]
                retry_after = max(1, int(math.ceil((oldest + self.window_seconds) - now)))
                return False, retry_after

            timestamps.append(now)
            return True, 0

    def reset(self) -> None:
        """Clears all tracked client request timestamps."""
        with self._lock:
            self._requests.clear()


rate_limiter = SlidingWindowRateLimiter()


async def enforce_rate_limit(request: Request) -> None:
    """FastAPI dependency enforcing per-IP sliding-window rate limits."""
    client_ip = request.client.host if request.client else "unknown"
    allowed, retry_after = rate_limiter.is_allowed(client_ip)
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded. Please retry later.",
            headers={"Retry-After": str(retry_after)},
        )
