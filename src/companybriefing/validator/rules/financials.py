"""재무 규칙 — 연결 기준 최근 4개년, 영업이익률 계산값 검증."""

from __future__ import annotations

from companybriefing.models.company import CompanyProfile, ValidationIssue


def check(profile: CompanyProfile) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    if not profile.financials:
        return issues

    if len(profile.financials) < 4:
        issues.append(
            ValidationIssue(
                code="FINANCIALS_LT_4Y",
                severity="warning",
                field="financials",
                message=f"연결 재무가 4개년 미만입니다({len(profile.financials)}개년).",
            )
        )

    for fy in profile.financials:
        # 영업이익률이 존재하면 반드시 계산(computed)값이어야 한다. 없으면(미공시) 검사 제외.
        if fy.operating_margin is not None and not fy.operating_margin.computed:
            issues.append(
                ValidationIssue(
                    code="MARGIN_NOT_COMPUTED",
                    severity="error",
                    field=f"financials.{fy.fiscal_year}.operating_margin",
                    message="영업이익률은 계산(computed) 값이어야 합니다.",
                )
            )
    return issues
