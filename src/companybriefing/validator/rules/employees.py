"""직원수 규칙 — basis(연결 총원 > 연결 종속 합산 > 별도)와 기준일을 반드시 동반."""

from __future__ import annotations

from companybriefing.models.company import CompanyProfile, ValidationIssue
from companybriefing.models.enums import EMPLOYEE_BASIS_PRIORITY


def check(profile: CompanyProfile) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    emp = profile.employees
    if not emp.is_present:
        return issues  # 미공시는 정상 (fail-soft)

    if emp.basis is None:
        issues.append(
            ValidationIssue(
                code="EMPLOYEE_BASIS_MISSING",
                severity="error",
                field="employees.basis",
                message="직원수 basis(연결총원/연결합산/별도)가 명시되지 않았습니다.",
            )
        )
    elif emp.basis not in EMPLOYEE_BASIS_PRIORITY:
        issues.append(
            ValidationIssue(
                code="EMPLOYEE_BASIS_INVALID",
                severity="error",
                field="employees.basis",
                message=f"직원수 basis 가 허용되지 않는 값입니다: {emp.basis}",
            )
        )
    if emp.as_of is None:
        issues.append(
            ValidationIssue(
                code="EMPLOYEE_ASOF_MISSING",
                severity="error",
                field="employees.as_of",
                message="직원수 기준일이 없습니다. 기준일은 필수입니다.",
            )
        )
    return issues
