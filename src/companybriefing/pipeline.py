"""파이프라인 오케스트레이터.

회사명 → 식별 → 국가별 어댑터 → 파싱 → 검증 → 보고서(JSON+HTML).
예외는 삼키지 않고 error_code 로 분류하여 PipelineResult 로 표준화한다 (docs/exceptions.md).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC
from typing import Any, Literal

import companybriefing.adapters  # noqa: F401 - 어댑터 등록(bootstrap) 부수효과
from companybriefing.adapters import registry
from companybriefing.core.errors import PipelineError, ValidationError
from companybriefing.core.logging import get_logger
from companybriefing.models.company import CompanyProfile
from companybriefing.parser import FactsParser
from companybriefing.report.renderer import RenderResult, render
from companybriefing.resolver.resolver import DirectoryResolver
from companybriefing.validator.validator import Validator

log = get_logger(__name__)


@dataclass
class ErrorInfo:
    error_code: str
    message: str


@dataclass
class PipelineResult:
    status: Literal["ok", "partial", "failed"]
    company: str
    profile: CompanyProfile | None = None
    json: dict[str, Any] | None = None
    html: str | None = None
    errors: list[ErrorInfo] = field(default_factory=list)


def run(
    company_name: str, *, offline: bool = False, force_online: bool = False
) -> PipelineResult:
    resolver = DirectoryResolver()
    parser = FactsParser()
    validator = Validator()

    try:
        identity = resolver.identify(company_name)
        adapter = registry.get(identity.country)
        raw = adapter.fetch_disclosures(identity, offline=offline, force_online=force_online)
        profile = parser.parse(raw, identity)
        # 시가총액은 공시에 없으므로, 미설정이고 네트워크 허용 시 yahoo/naver 에서 인용 보강.
        if profile.market_cap is None and not offline:
            _enrich_market_cap(profile)
        profile = validator.validate(profile)
        result: RenderResult = render(profile)
    except ValidationError as exc:
        log.error("검증 실패: %s", exc.message)
        return PipelineResult(
            status="failed",
            company=company_name,
            errors=[ErrorInfo(exc.error_code, exc.message)],
        )
    except PipelineError as exc:
        log.error("[%s] %s", exc.error_code, exc.message)
        return PipelineResult(
            status="failed",
            company=company_name,
            errors=[ErrorInfo(exc.error_code, exc.message)],
        )

    status: Literal["ok", "partial"] = "ok" if _is_complete(profile) else "partial"
    return PipelineResult(
        status=status,
        company=company_name,
        profile=profile,
        json=result.json,
        html=result.html,
    )


def _enrich_market_cap(profile: CompanyProfile) -> None:
    """시총 보강(naver→yahoo). 네트워크 실패는 미공시로 남기고 파이프라인 지속(fail-soft)."""
    from datetime import datetime

    from companybriefing.adapters.marketcap import market_cap_source_url, resolve_market_cap
    from companybriefing.models.enums import SourceType
    from companybriefing.models.sourced import SourceRef

    try:
        mc = resolve_market_cap(profile.identity)
    except Exception as exc:  # noqa: BLE001 - 시총 보조소스 실패는 치명적이지 않음
        log.warning("시가총액 보강 실패(미공시로 처리): %s", exc)
        return
    if mc is None:
        return
    profile.market_cap = mc
    src_type = {"yahoo": SourceType.YAHOO, "naver": SourceType.NAVER}[mc.method]
    profile.sources.append(
        SourceRef(
            source_id=f"market:{mc.method}",
            source_type=src_type,
            url=market_cap_source_url(mc.method, profile.identity),
            retrieved_at=datetime.now(UTC),
        )
    )


def _is_complete(profile: CompanyProfile) -> bool:
    """핵심 섹션(재무·시총) 충족 여부로 ok/partial 판정."""
    return bool(profile.financials) and profile.market_cap is not None
