"""시가총액 규칙 — 보조 소스(yahoo/naver) 인용 시 소스 표기 확인."""

from __future__ import annotations

from companybriefing.models.company import CompanyProfile, ValidationIssue


def check(profile: CompanyProfile) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    mc = profile.market_cap
    if mc is None:
        return issues  # 미공시 정상

    if mc.method in ("yahoo", "naver"):
        # 보조 소스 인용 — 소스 별도표기 확인(경고로 가시화).
        issues.append(
            ValidationIssue(
                code="MARKETCAP_SECONDARY_SOURCE",
                severity="warning",
                field="market_cap.method",
                message=f"시총이 보조 소스({mc.method})에서 인용됨. 보고서에 소스 표기 필요.",
            )
        )
    return issues
