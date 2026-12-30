"""Small in-process rate limiter: sliding window per client address.

Zero cost and no extra service. Good for the single-worker deployment this project
runs (see Dockerfile); several workers would each keep their own counts. Behind a
reverse proxy, run uvicorn with --proxy-headers so the client address is the real one.
"""

import math
import time
from collections import deque
from threading import Lock

from fastapi import HTTPException, Request, status

from app.core.config import settings

_MAX_KEYS = 10_000
_limiters: list["RateLimit"] = []


class RateLimit:
    def __init__(self, name: str, limit: int, window_seconds: int):
        self.name, self.limit, self.window = name, limit, window_seconds
        self._hits: dict[str, deque] = {}
        self._lock = Lock()
        _limiters.append(self)

    def __call__(self, request: Request) -> None:
        if not settings.RATE_LIMIT_ENABLED:
            return
        key = request.client.host if request.client else "unknown"
        now = time.monotonic()
        with self._lock:
            if len(self._hits) > _MAX_KEYS:
                self._prune(now)
            hits = self._hits.setdefault(key, deque())
            while hits and now - hits[0] >= self.window:
                hits.popleft()
            if len(hits) >= self.limit:
                retry = max(1, math.ceil(self.window - (now - hits[0])))
                raise HTTPException(
                    status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Quá nhiều yêu cầu. Vui lòng thử lại sau.",
                    headers={"Retry-After": str(retry)},
                )
            hits.append(now)

    def _prune(self, now: float) -> None:
        for key in [k for k, v in self._hits.items() if not v or now - v[-1] >= self.window]:
            del self._hits[key]

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


def reset_all() -> None:
    for limiter in _limiters:
        limiter.reset()


# Limits per client address. Generous for real use, tight enough to blunt guessing and
# to keep CPU inference and the shared public OSRM server from being hammered.
login_limit = RateLimit("auth.login", limit=10, window_seconds=60)
register_limit = RateLimit("auth.register", limit=5, window_seconds=600)
detect_limit = RateLimit("ai.detect", limit=20, window_seconds=60)
upload_limit = RateLimit("images.upload", limit=30, window_seconds=60)
reports_limit = RateLimit("reports.create", limit=30, window_seconds=600)
password_limit = RateLimit("auth.password", limit=5, window_seconds=600)
routes_limit = RateLimit("routes.compare", limit=30, window_seconds=60)
