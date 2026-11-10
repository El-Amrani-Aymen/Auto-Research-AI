"""Construct the shared HTTP client from validated settings."""

from autoresearch.cache.disk import DiskCache
from autoresearch.http.client import HttpClient
from autoresearch.settings import Settings


def create_http_client(settings: Settings) -> HttpClient:
    return HttpClient(
        user_agent=settings.user_agent,
        contact_email=settings.contact_email,
        timeout_seconds=settings.http_timeout_seconds,
        requests_per_second=settings.http_requests_per_second,
        retry_attempts=settings.http_retry_attempts,
        cache=DiskCache(settings.cache_dir, "http"),
    )
