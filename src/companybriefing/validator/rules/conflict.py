"""데이터 충돌 규칙 (ADR-005) — 소스 우선순위로 단일 문서/값 채택. 혼합 금지."""

from __future__ import annotations

from collections.abc import Callable

from companybriefing.models.enums import source_rank
from companybriefing.models.raw import RawDocument


def pick_doc(
    docs: list[RawDocument], has_field: Callable[[RawDocument], bool]
) -> RawDocument | None:
    """해당 필드를 가진 문서 중 소스 우선순위 최상위 1개를 반환. 없으면 None."""
    candidates = [d for d in docs if has_field(d)]
    if not candidates:
        return None
    return min(candidates, key=lambda d: source_rank(d.source_type))
