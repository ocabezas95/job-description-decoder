import asyncio
import hashlib
import ipaddress
import json
import logging
import os
import time
import urllib.error
import urllib.request
import uuid
from collections import defaultdict, deque
from typing import Deque, Dict, Iterable, List, Optional, Tuple
from urllib.parse import urlparse

from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

logger = logging.getLogger(__name__)

MAX_TEXT_CHARS = 15000
MAX_REQUEST_BYTES = 45000
MAX_MATCH_UPLOAD_BYTES = 4 * 1024 * 1024
RATE_LIMIT_REQUESTS = 20
RATE_LIMIT_WINDOW_SECONDS = 60
RATE_LIMIT_STORE_TIMEOUT_SECONDS = 2

RATE_LIMIT_SCRIPT = """
local current_time = redis.call("TIME")
local now_ms = tonumber(current_time[1]) * 1000 + math.floor(tonumber(current_time[2]) / 1000)
local window_ms = tonumber(ARGV[1])
local request_limit = tonumber(ARGV[2])

redis.call("ZREMRANGEBYSCORE", KEYS[1], "-inf", now_ms - window_ms)
local request_count = redis.call("ZCARD", KEYS[1])
if request_count >= request_limit then
    local oldest = redis.call("ZRANGE", KEYS[1], 0, 0, "WITHSCORES")
    local retry_after = math.ceil((tonumber(oldest[2]) + window_ms - now_ms) / 1000)
    return {0, math.max(1, retry_after)}
end

redis.call("ZADD", KEYS[1], now_ms, ARGV[3])
redis.call("PEXPIRE", KEYS[1], window_ms)
return {1, 0}
"""

RATE_LIMIT_UNAVAILABLE_DETAIL = "Rate limit service unavailable. Please try again later."


def get_allowed_origins() -> List[str]:
    raw_value = os.getenv("ALLOWED_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000")
    return [origin.strip() for origin in raw_value.split(",") if origin.strip()]


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        response: Response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "frame-ancestors 'none'; "
            "base-uri 'self'; "
            "form-action 'self'"
        )
        return response


def _too_large_response(is_upload: bool) -> JSONResponse:
    return JSONResponse(
        content={
            "detail": (
                "Request is too large. Resume uploads are limited to 4 MB."
                if is_upload
                else "Request is too large. Limit pasted content to 15,000 characters per field."
            )
        },
        status_code=413,
    )


class RequestSizeLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        content_length = request.headers.get("content-length")
        # Only a multipart resume upload to the match routes gets the large limit.
        # JSON and text bodies, even to those routes, keep the small one.
        is_upload = (
            request.url.path in {"/match", "/analyze-match"}
            and request.headers.get("content-type", "").lower().startswith("multipart/form-data")
        )
        limit = MAX_MATCH_UPLOAD_BYTES if is_upload else MAX_REQUEST_BYTES
        try:
            parsed_content_length = int(content_length) if content_length else 0
        except (TypeError, ValueError):
            parsed_content_length = 0
        if parsed_content_length < 0:
            parsed_content_length = 0
        if parsed_content_length > limit:
            return _too_large_response(is_upload)

        if not parsed_content_length:
            received_messages = []
            received_size = 0
            more_body = True
            while more_body:
                message = await request.receive()
                if message["type"] == "http.disconnect":
                    break
                body = message.get("body", b"")
                received_size += len(body)
                if received_size > limit:
                    return _too_large_response(is_upload)
                received_messages.append(message)
                more_body = message.get("more_body", False)

            replay_index = 0

            async def replay_receive():
                nonlocal replay_index
                if replay_index < len(received_messages):
                    message = received_messages[replay_index]
                    replay_index += 1
                    return message
                return {"type": "http.request", "body": b"", "more_body": False}

            request._receive = replay_receive
        return await call_next(request)


class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(
        self,
        app,
        protected_paths: Iterable[str],
        request_limit: int = RATE_LIMIT_REQUESTS,
        window_seconds: int = RATE_LIMIT_WINDOW_SECONDS,
    ):
        super().__init__(app)
        self.protected_paths = set(protected_paths)
        self.request_limit = request_limit
        self.window_seconds = window_seconds
        self.redis_url = os.getenv("UPSTASH_REDIS_REST_URL", "").strip().rstrip("/")
        self.redis_token = os.getenv("UPSTASH_REDIS_REST_TOKEN", "").strip()
        self.is_vercel = os.getenv("VERCEL") == "1"
        self.requests_by_client: Dict[str, Deque[float]] = defaultdict(deque)

    async def dispatch(self, request: Request, call_next):
        if request.url.path not in self.protected_paths:
            return await call_next(request)

        if self.redis_url or self.redis_token or self.is_vercel:
            problem = self._store_configuration_problem()
            if problem:
                logger.error("rate_limit_store_misconfigured reason=%s", problem)
                return self._unavailable_response()

            client_ip = self._get_client_ip(request)
            if client_ip is None:
                logger.error("rate_limit_client_ip_unavailable")
                return self._unavailable_response()

            try:
                allowed, retry_after = await asyncio.to_thread(
                    self._check_shared_limit,
                    client_ip,
                )
            except (
                OSError,
                TimeoutError,
                urllib.error.URLError,
                json.JSONDecodeError,
                KeyError,
                TypeError,
                ValueError,
            ) as exc:
                logger.error(
                    "rate_limit_store_error error_type=%s",
                    type(exc).__name__,
                )
                return self._unavailable_response()

            if not allowed:
                return self._limited_response(retry_after)
            return await call_next(request)

        client_ip = self._get_client_ip(request) or "unknown"
        if not self._allow_in_memory(client_ip):
            return self._limited_response(self.window_seconds)

        return await call_next(request)

    def _store_configuration_problem(self) -> Optional[str]:
        """Say what is wrong with the Upstash settings, never the values themselves."""
        if not self.redis_url:
            return "url_missing"
        if not self.redis_token:
            return "token_missing"
        if self.redis_url[0] in "\"'" or self.redis_token[0] in "\"'":
            return "value_wrapped_in_quotes"
        parsed_url = urlparse(self.redis_url)
        if parsed_url.scheme != "https":
            return "url_must_start_with_https"
        if not parsed_url.netloc:
            return "url_has_no_host"
        return None

    def _has_valid_store_configuration(self) -> bool:
        return self._store_configuration_problem() is None

    def _get_client_ip(self, request: Request) -> Optional[str]:
        if self.is_vercel:
            forwarded_for = request.headers.get("x-forwarded-for")
            if not forwarded_for:
                return None
            candidate = forwarded_for.split(",", 1)[0].strip()
            try:
                return str(ipaddress.ip_address(candidate))
            except ValueError:
                return None

        return request.client.host if request.client else None

    def _check_shared_limit(self, client_ip: str) -> Tuple[bool, int]:
        client_key = hashlib.sha256(client_ip.encode("utf-8")).hexdigest()
        redis_key = f"job-description-decoder:rate-limit:{client_key}"
        command = [
            "EVAL",
            RATE_LIMIT_SCRIPT,
            "1",
            redis_key,
            str(self.window_seconds * 1000),
            str(self.request_limit),
            uuid.uuid4().hex,
        ]
        request = urllib.request.Request(
            self.redis_url,
            data=json.dumps(command).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self.redis_token}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        with urllib.request.urlopen(
            request,
            timeout=RATE_LIMIT_STORE_TIMEOUT_SECONDS,
        ) as response:
            response_data = json.loads(response.read().decode("utf-8"))

        result = response_data["result"]
        if (
            not isinstance(result, list)
            or len(result) != 2
            or type(result[0]) is not int
            or type(result[1]) is not int
        ):
            raise ValueError("Invalid rate limit response")
        return result[0] == 1, max(1, result[1])

    def _allow_in_memory(self, client_ip: str) -> bool:
        now = time.monotonic()
        idle_clients = []
        for known_ip, timestamps in self.requests_by_client.items():
            while timestamps and now - timestamps[0] > self.window_seconds:
                timestamps.popleft()
            if not timestamps:
                idle_clients.append(known_ip)
        for known_ip in idle_clients:
            del self.requests_by_client[known_ip]

        timestamps = self.requests_by_client[client_ip]
        while timestamps and now - timestamps[0] > self.window_seconds:
            timestamps.popleft()

        if len(timestamps) >= self.request_limit:
            return False

        timestamps.append(now)
        return True

    @staticmethod
    def _limited_response(retry_after: int) -> JSONResponse:
        return JSONResponse(
            content={"detail": "Too many analysis requests. Please wait a minute and try again."},
            status_code=429,
            headers={"Retry-After": str(retry_after)},
        )

    @staticmethod
    def _unavailable_response() -> JSONResponse:
        return JSONResponse(
            content={"detail": RATE_LIMIT_UNAVAILABLE_DETAIL},
            status_code=503,
        )
