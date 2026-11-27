"""Sliding-window rate limiter for anonymous zero-PII farmer scan submissions."""

from __future__ import annotations

import time
from collections import defaultdict, deque
from threading import Lock
from uuid import UUID

from app.core.exceptions import DomainRateLimitError


class SlidingWindowRateLimiter:
    """In-memory sliding-window rate limiter keyed by device_client_id and client_ip."""

    def __init__(
        self,
        *,
        max_per_device: int = 10,
        max_per_ip: int = 60,
        window_seconds: int = 60,
    ) -> None:
        self._max_per_device = max_per_device
        self._max_per_ip = max_per_ip
        self._window_seconds = window_seconds
        self._device_hits: dict[str, deque[float]] = defaultdict(deque)
        self._ip_hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def _prune(self, bucket: deque[float], cutoff: float) -> None:
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()

    def check_and_consume(
        self,
        *,
        device_client_id: UUID,
        client_ip: str,
        units: int = 1,
        now_monotonic: float | None = None,
    ) -> None:
        """Consume `units` from device and IP buckets, or raise DomainRateLimitError (429)."""
        if units <= 0:
            return
        now = time.monotonic() if now_monotonic is None else now_monotonic
        cutoff = now - self._window_seconds
        device_key = str(device_client_id)
        ip_key = client_ip.strip() or "unknown"

        with self._lock:
            dev_bucket = self._device_hits[device_key]
            ip_bucket = self._ip_hits[ip_key]
            self._prune(dev_bucket, cutoff)
            self._prune(ip_bucket, cutoff)

            if len(dev_bucket) + units > self._max_per_device:
                raise DomainRateLimitError(
                    f"Rate limit exceeded for device_client_id; max {self._max_per_device} scans "
                    f"per {self._window_seconds}s.",
                    error_code="ERR_RATE_LIMITED",
                )
            if len(ip_bucket) + units > self._max_per_ip:
                raise DomainRateLimitError(
                    f"Rate limit exceeded for client IP; max {self._max_per_ip} scans "
                    f"per {self._window_seconds}s.",
                    error_code="ERR_RATE_LIMITED",
                )

            for _ in range(units):
                dev_bucket.append(now)
                ip_bucket.append(now)

    def reset(self) -> None:
        """Clear all tracked rate-limit windows (useful for test isolation)."""
        with self._lock:
            self._device_hits.clear()
            self._ip_hits.clear()
