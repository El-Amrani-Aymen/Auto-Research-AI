"""Synchronous JSON HTTP client with throttling, retries, and optional disk caching."""

from __future__ import annotations

import json
import logging
import time
from collections.abc import Callable
from dataclasses import dataclass
from email.utils import parsedate_to_datetime
from threading import Lock
from typing import Protocol
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from autoresearch.cache.disk import DiskCache

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class HttpResponse:
    status_code: int
    headers: dict[str, str]
    body: bytes


class Transport(Protocol):
    def request(
        self,
        method: str,
        url: str,
        headers: dict[str, str],
        body: bytes | None,
        timeout: float,
    ) -> HttpResponse: ...


class UrllibTransport:
    def request(
        self,
        method: str,
        url: str,
        headers: dict[str, str],
        body: bytes | None,
        timeout: float,
    ) -> HttpResponse:
        request = Request(url, data=body, headers=headers, method=method)
        try:
            with urlopen(request, timeout=timeout) as response:
                return HttpResponse(
                    response.status,
                    {key.lower(): value for key, value in response.headers.items()},
                    response.read(),
                )
        except HTTPError as exc:
            return HttpResponse(
                exc.code,
                {key.lower(): value for key, value in exc.headers.items()},
                exc.read(),
            )
        except (URLError, TimeoutError) as exc:
            raise HttpRequestError(f"HTTP request failed: {exc}") from exc


class HttpRequestError(RuntimeError):
    """A network request failed or returned a non-success status."""


class RateLimiter:
    def __init__(
        self,
        requests_per_second: float,
        *,
        clock: Callable[[], float] = time.monotonic,
        sleeper: Callable[[float], None] = time.sleep,
    ) -> None:
        if requests_per_second <= 0:
            raise ValueError("requests_per_second must be positive")
        self.interval = 1.0 / requests_per_second
        self._clock = clock
        self._sleep = sleeper
        self._next_allowed = 0.0
        self._lock = Lock()

    def wait(self) -> None:
        with self._lock:
            now = self._now()
            delay = max(0.0, self._next_allowed - now)
            if delay:
                self._sleep(delay)
            self._next_allowed = max(self._next_allowed, self._now()) + self.interval

    def _now(self) -> float:
        return self._clock()


class HttpClient:
    def __init__(
        self,
        *,
        user_agent: str,
        contact_email: str | None = None,
        timeout_seconds: float,
        requests_per_second: float,
        retry_attempts: int,
        cache: DiskCache,
        transport: Transport | None = None,
        sleeper: Callable[[float], None] = time.sleep,
    ) -> None:
        if timeout_seconds <= 0 or retry_attempts < 0:
            raise ValueError("timeout must be positive and retry_attempts cannot be negative")
        self.user_agent = user_agent
        self.contact_email = contact_email
        self.timeout_seconds = timeout_seconds
        self.retry_attempts = retry_attempts
        self.cache = cache
        self.transport = transport or UrllibTransport()
        self.rate_limiter = RateLimiter(requests_per_second)
        self._sleep = sleeper

    def request_json(
        self,
        method: str,
        url: str,
        *,
        payload: object | None = None,
        headers: dict[str, str] | None = None,
        cache_get: bool = False,
    ) -> object:
        body = (
            json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
            if payload is not None
            else None
        )
        request_headers = dict(headers or {})
        if body is not None:
            request_headers.setdefault("Content-Type", "application/json")
        response = self.request_bytes(
            method,
            url,
            headers=request_headers,
            body=body,
            cache_get=cache_get,
        )
        try:
            return json.loads(response.body)
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise HttpRequestError("HTTP response was not valid JSON") from exc

    def request_bytes(
        self,
        method: str,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        body: bytes | None = None,
        cache_get: bool = False,
    ) -> HttpResponse:
        normalized_method = method.upper()
        request_headers = {"User-Agent": self.user_agent, **(headers or {})}
        if self.contact_email:
            request_headers.setdefault("From", self.contact_email)
        cache_key = self.cache.key(
            {
                "method": normalized_method,
                "url": url,
                "headers": {key.lower(): value for key, value in request_headers.items()},
                "body": body,
            }
        )
        if cache_get and normalized_method == "GET":
            cached = self.cache.get_bytes(cache_key)
            if cached is not None:
                return HttpResponse(200, {"x-cache": "hit"}, cached)

        for attempt in range(self.retry_attempts + 1):
            self.rate_limiter.wait()
            try:
                response = self.transport.request(
                    normalized_method, url, request_headers, body, self.timeout_seconds
                )
            except HttpRequestError:
                if attempt >= self.retry_attempts:
                    raise
                self._backoff(attempt)
                continue
            if response.status_code in {429, 500, 502, 503, 504}:
                if attempt >= self.retry_attempts:
                    raise HttpRequestError(
                        f"HTTP request failed after retries with status {response.status_code}"
                    )
                self._backoff(attempt, response.headers.get("retry-after"))
                continue
            if not 200 <= response.status_code < 300:
                raise HttpRequestError(f"HTTP request failed with status {response.status_code}")
            if cache_get and normalized_method == "GET":
                self.cache.set_bytes(cache_key, response.body)
            return response
        raise AssertionError("retry loop exited unexpectedly")

    def _backoff(self, attempt: int, retry_after: str | None = None) -> None:
        delay = min(0.25 * (2**attempt), 4.0)
        if retry_after:
            try:
                delay = min(max(float(retry_after), 0.0), 30.0)
            except ValueError:
                try:
                    retry_time = parsedate_to_datetime(retry_after).timestamp()
                    delay = min(max(retry_time - time.time(), 0.0), 30.0)
                except (TypeError, ValueError, OverflowError):
                    pass
        logger.warning("Retrying HTTP request", extra={"attempt": attempt + 1, "delay": delay})
        self._sleep(delay)
