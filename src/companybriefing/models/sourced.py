"""Sourced[T] — 모든 leaf 값에 출처/기준일/기준을 강제하는 제네릭 래퍼 (ADR-003)."""

from __future__ import annotations

from datetime import date, datetime
from typing import Generic, TypeVar

from pydantic import BaseModel

from companybriefing.models.enums import Basis, SourceType

T = TypeVar("T")


class SourceRef(BaseModel):
    """공시 문서 출처 참조."""

    source_id: str
    source_type: SourceType
    url: str | None = None
    retrieved_at: datetime


class Sourced(BaseModel, Generic[T]):
    """출처를 동반하는 단일 값.

    - disclosed=False → 미공시 (value는 None). 보고서에서 `미공시`로 렌더.
    - computed=True   → 허용된 계산(영업이익률/시총/직원 합산/제품비중)으로 산출됨.
    """

    value: T | None = None
    disclosed: bool = True
    source_id: str | None = None
    as_of: date | None = None
    basis: Basis | None = None
    computed: bool = False

    @classmethod
    def undisclosed(cls) -> Sourced[T]:
        """미공시 값을 생성한다."""
        return cls(value=None, disclosed=False)

    @property
    def is_present(self) -> bool:
        return self.disclosed and self.value is not None
