"""
Rate Limiting and Request ID Middleware.
"""

import time
import uuid
from typing import Dict, Tuple
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response, JSONResponse


class RequestContextMiddleware(BaseHTTPMiddleware):
    """
    Attaches a unique request_id to each incoming request and response headers.
    """
    async def dispatch(self, request: Request, call_next) -> Response:
        request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
        request.state.request_id = request_id
        start_time = time.time()

        response = await call_next(request)

        process_time = (time.time() - start_time) * 1000
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Response-Time-Ms"] = f"{process_time:.2f}"
        return response


class InMemoryRateLimiter:
    """
    Sliding window rate limiter for development and local testing.
    """
    def __init__(self, requests_per_minute: int = 120):
        self.rate = requests_per_minute
        self._clients: Dict[str, list] = {}

    def is_allowed(self, client_ip: str) -> bool:
        now = time.time()
        window_start = now - 60.0

        if client_ip not in self._clients:
            self._clients[client_ip] = [now]
            return True

        # Purge older timestamps
        self._clients[client_ip] = [ts for ts in self._clients[client_ip] if ts > window_start]

        if len(self._clients[client_ip]) < self.rate:
            self._clients[client_ip].append(now)
            return True

        return False
