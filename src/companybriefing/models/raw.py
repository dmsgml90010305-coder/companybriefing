"""어댑터 → 파서 사이에서 오가는 원본 공시 묶음."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from companybriefing.models.enums import SourceType


class RawDocument(BaseModel):
    """단일 원본 공시 문서/표. payload는 소스별 원형(dict) 그대로 보관."""

    source_type: SourceType
    doc_id: str
    url: str | None = None
    retrieved_at: datetime
    payload: dict[str, Any] = Field(default_factory=dict)


class RawBundle(BaseModel):
    documents: list[RawDocument] = Field(default_factory=list)
    fetched_at: datetime

    def by_source(self, source_type: SourceType) -> list[RawDocument]:
        return [d for d in self.documents if d.source_type == source_type]
