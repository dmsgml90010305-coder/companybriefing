"""공통 HTTP 클라이언트 — 재시도/백오프 + rate limit 처리 (docs/exceptions.md)."""

from __future__ import annotations

from typing import Any

import httpx
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from companybriefing.core.errors import RateLimitError, SourceUnavailableError
from companybriefing.core.logging import get_logger

log = get_logger(__name__)

_TIMEOUT = httpx.Timeout(20.0)


@retry(
    retry=retry_if_exception_type(RateLimitError),
    stop=stop_after_attempt(4),
    wait=wait_exponential(multiplier=1, min=1, max=20),
    reraise=True,
)
def get_json(
    url: str, *, params: dict[str, Any] | None = None, headers: dict[str, str] | None = None
) -> dict[str, Any]:
    """GET → JSON. 429는 RateLimitError(재시도), 그 외 5xx/네트워크는 SourceUnavailableError."""
    try:
        resp = httpx.get(url, params=params, headers=headers, timeout=_TIMEOUT)
    except httpx.HTTPError as exc:
        raise SourceUnavailableError(f"네트워크 오류: {url} ({exc})") from exc
    if resp.status_code == 429:
        raise RateLimitError(f"rate limit: {url}")
    if resp.status_code >= 500:
        raise SourceUnavailableError(f"서버 오류 {resp.status_code}: {url}")
    resp.raise_for_status()
    data: dict[str, Any] = resp.json()
    return data


@retry(
    retry=retry_if_exception_type(RateLimitError),
    stop=stop_after_attempt(4),
    wait=wait_exponential(multiplier=1, min=1, max=20),
    reraise=True,
)
def post_json(
    url: str, *, json_body: dict[str, Any], headers: dict[str, str] | None = None
) -> dict[str, Any]:
    """POST(JSON body) → JSON. MOPS 등 JSON API 용. 429 재시도, 5xx는 SourceUnavailableError."""
    try:
        resp = httpx.post(url, json=json_body, headers=headers, timeout=_TIMEOUT)
    except httpx.HTTPError as exc:
        raise SourceUnavailableError(f"네트워크 오류: {url} ({exc})") from exc
    if resp.status_code == 429:
        raise RateLimitError(f"rate limit: {url}")
    if resp.status_code >= 500:
        raise SourceUnavailableError(f"서버 오류 {resp.status_code}: {url}")
    resp.raise_for_status()
    data: dict[str, Any] = resp.json()
    return data


@retry(
    retry=retry_if_exception_type(RateLimitError),
    stop=stop_after_attempt(4),
    wait=wait_exponential(multiplier=1, min=1, max=20),
    reraise=True,
)
def get_bytes(url: str, *, headers: dict[str, str] | None = None) -> bytes:
    try:
        resp = httpx.get(url, headers=headers, timeout=_TIMEOUT)
    except httpx.HTTPError as exc:
        raise SourceUnavailableError(f"네트워크 오류: {url} ({exc})") from exc
    if resp.status_code == 429:
        raise RateLimitError(f"rate limit: {url}")
    if resp.status_code >= 500:
        raise SourceUnavailableError(f"서버 오류 {resp.status_code}: {url}")
    resp.raise_for_status()
    return resp.content
