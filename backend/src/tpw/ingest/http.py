"""Shared HTTP retry helpers for external data sources (PRD P11)."""

from __future__ import annotations

import logging
import time
from collections.abc import Callable, Collection
from typing import Any

import httpx

logger = logging.getLogger(__name__)

RETRYABLE_STATUS_CODES: frozenset[int] = frozenset({429, 500, 502, 503, 504})


def request_with_retries(
    client: httpx.Client,
    method: str,
    url: str,
    *,
    max_retries: int = 3,
    backoff_seconds: float = 1.0,
    retry_statuses: Collection[int] = RETRYABLE_STATUS_CODES,
    sleep_fn: Callable[[float], None] = time.sleep,
    **kwargs: Any,
) -> httpx.Response:
    """Send an HTTP request with bounded retries and exponential backoff."""
    attempt = 0
    while True:
        try:
            response = client.request(method, url, **kwargs)
            if response.status_code in retry_statuses and attempt < max_retries:
                delay = backoff_seconds * (2**attempt)
                logger.warning(
                    "HTTP %s %s returned %s; retrying in %.1fs (%d/%d)",
                    method,
                    url,
                    response.status_code,
                    delay,
                    attempt + 1,
                    max_retries,
                )
                sleep_fn(delay)
                attempt += 1
                continue
            response.raise_for_status()
            return response
        except (httpx.TimeoutException, httpx.ConnectError, httpx.RemoteProtocolError) as exc:
            if attempt >= max_retries:
                raise
            delay = backoff_seconds * (2**attempt)
            logger.warning(
                "HTTP %s %s failed with %s; retrying in %.1fs (%d/%d)",
                method,
                url,
                type(exc).__name__,
                delay,
                attempt + 1,
                max_retries,
            )
            sleep_fn(delay)
            attempt += 1
