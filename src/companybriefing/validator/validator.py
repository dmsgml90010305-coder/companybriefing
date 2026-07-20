"""Validator — 규칙 오케스트레이션 (가장 중요한 모듈).

규칙을 순서대로 적용하여 profile 을 정규화하고 ValidationReport 를 채운다.
error(severity) 가 하나라도 있으면 hard-fail(ValidationError) 로 보고서 생성을 차단한다.
"""

from __future__ import annotations

from companybriefing.core.errors import ValidationError
from companybriefing.core.logging import get_logger
from companybriefing.models.company import CompanyProfile
from companybriefing.validator.rules import (
    consolidation,
    employees,
    financials,
    marketcap,
    no_inference,
    product_mix,
)

log = get_logger(__name__)

_RULES = (
    consolidation.check,
    employees.check,
    product_mix.check,  # business 정규화(기타 합산) 포함
    financials.check,
    marketcap.check,
    no_inference.check,
)


class Validator:
    def validate(self, profile: CompanyProfile, *, raise_on_error: bool = True) -> CompanyProfile:
        for rule in _RULES:
            profile.validation.issues.extend(rule(profile))

        errors = profile.validation.errors
        profile.validation.passed = not errors
        if errors:
            log.warning("검증 실패: %d개 error", len(errors))
            if raise_on_error:
                raise ValidationError(
                    "무결성 검증 실패 — 보고서 생성을 중단합니다. "
                    + "; ".join(f"[{e.code}] {e.message}" for e in errors),
                    report=profile.validation,
                )
        return profile
