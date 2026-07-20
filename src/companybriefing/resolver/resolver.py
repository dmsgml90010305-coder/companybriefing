"""Resolver — 회사명 → Identity(국가 판별 포함)."""

from __future__ import annotations

from companybriefing.core.errors import ResolutionError
from companybriefing.core.logging import get_logger
from companybriefing.models.company import Identity
from companybriefing.resolver.directory import lookup

log = get_logger(__name__)


class DirectoryResolver:
    """디렉토리 우선 식별. (온라인 검색 폴백은 확장 지점으로 남겨둠.)"""

    def identify(self, company_name: str) -> Identity:
        if not company_name or not company_name.strip():
            raise ResolutionError("회사명이 비어 있습니다.")
        ident = lookup(company_name)
        if ident is None:
            raise ResolutionError(
                f"회사를 식별하지 못했습니다: {company_name!r}. "
                "디렉토리에 없는 기업은 registry_id/국가를 등록해야 합니다."
            )
        log.info("식별: %s → %s (%s)", company_name, ident.name, ident.country)
        return ident
