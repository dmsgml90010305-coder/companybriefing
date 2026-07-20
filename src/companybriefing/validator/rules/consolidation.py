"""연결/별도 규칙 (ADR-004) — 연결 우선, 혼용 금지."""

from __future__ import annotations

from companybriefing.models.company import CompanyProfile, ValidationIssue
from companybriefing.models.enums import Basis


def check(profile: CompanyProfile) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    bases = {fy.basis for fy in profile.financials}
    consolidated = {Basis.consolidated, Basis.consolidated_total, Basis.consolidated_subsidiary_sum}

    has_consolidated = bool(bases & consolidated)
    has_separate = Basis.separate in bases

    if has_consolidated and has_separate:
        issues.append(
            ValidationIssue(
                code="CONSOLIDATION_MIXED",
                severity="error",
                field="financials.basis",
                message="재무 basis 에 연결/별도가 혼용되었습니다. 혼용 금지(연결 우선).",
            )
        )
    if profile.financials:
        profile.validation.consolidation_basis = (
            Basis.consolidated if has_consolidated else Basis.separate
        )
    return issues
