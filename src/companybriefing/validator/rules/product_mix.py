"""제품 비중 규칙 — 1% 미만은 '기타'로 합산. business_basis 부재 시 warning."""

from __future__ import annotations

from companybriefing.models.company import CompanyProfile, Segment, ValidationIssue
from companybriefing.models.sourced import Sourced

_OTHERS = "기타"
_THRESHOLD = 1.0


def check(profile: CompanyProfile) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    if not profile.business:
        return issues

    if profile.business_basis is None:
        issues.append(
            ValidationIssue(
                code="PRODUCT_BASIS_UNKNOWN",
                severity="warning",
                field="business_basis",
                message="제품 비중 기준(제품/제품매출/사업부문)이 불명확합니다.",
            )
        )

    kept: list[Segment] = []
    others_pct = 0.0
    others_src: str | None = None
    for seg in profile.business:
        pct = seg.revenue_pct.value or 0.0
        if pct < _THRESHOLD:
            others_pct += pct
            others_src = seg.revenue_pct.source_id
        else:
            kept.append(seg)

    if others_pct > 0:
        kept.append(
            Segment(
                name=Sourced[str](value=_OTHERS, source_id=others_src),
                revenue_pct=Sourced[float](
                    value=round(others_pct, 2), source_id=others_src, computed=True
                ),
            )
        )
    profile.business = kept
    return issues
