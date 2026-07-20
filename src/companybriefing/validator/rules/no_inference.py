"""추론 금지 규칙 — 허용되지 않은 필드에 계산/추정값이 들어갔는지 구조 검사.

허용되는 계산(computed=True 가능): 영업이익률, 시가총액(shares_x_price), 직원 합산, 제품비중.
그 외(대표, 설립연도, 지분율 등)에 computed=True 가 있으면 추정으로 간주 → error.
LLM 서술문 자체의 hallucination 은 narrator 의 post-check 에서 별도로 걸러진다.
"""

from __future__ import annotations

from companybriefing.models.company import CompanyProfile, ValidationIssue


def check(profile: CompanyProfile) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []

    if profile.representative.computed:
        issues.append(_inferred("representative", "대표"))
    if profile.establishment.computed:
        issues.append(_inferred("establishment", "설립일"))
    for i, sh in enumerate(profile.ownership):
        if sh.stake_pct.computed:
            issues.append(_inferred(f"ownership[{i}].stake_pct", "지분율"))
    return issues


def _inferred(field: str, label: str) -> ValidationIssue:
    return ValidationIssue(
        code="INFERENCE_FORBIDDEN",
        severity="error",
        field=field,
        message=f"{label}은(는) 추정 불가 항목입니다. 공시 원문 값만 허용됩니다.",
    )
