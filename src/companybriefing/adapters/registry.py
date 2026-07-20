"""국가 코드 → SourceAdapter 레지스트리 (ADR-001)."""

from __future__ import annotations

from collections.abc import Callable

from companybriefing.adapters.base import SourceAdapter
from companybriefing.core.errors import CountryUnsupportedError

_REGISTRY: dict[str, Callable[[], SourceAdapter]] = {}


def register(country: str, factory: Callable[[], SourceAdapter]) -> None:
    _REGISTRY[country.upper()] = factory


def get(country: str) -> SourceAdapter:
    factory = _REGISTRY.get(country.upper())
    if factory is None:
        raise CountryUnsupportedError(
            f"지원하지 않는 국가입니다: {country}. (지원: {', '.join(sorted(_REGISTRY))})"
        )
    return factory()


def supported_countries() -> list[str]:
    return sorted(_REGISTRY)
