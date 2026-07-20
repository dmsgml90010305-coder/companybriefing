"""13개 대상 기업 E2E 테스트 — 오프라인 fixture 기반, 결정론적."""

from __future__ import annotations

import pytest

from companybriefing.models.company import CompanyProfile
from companybriefing.models.enums import Basis
from companybriefing.pipeline import run
from conftest import TARGET_COMPANIES

CONSOLIDATED = {
    Basis.consolidated,
    Basis.consolidated_total,
    Basis.consolidated_subsidiary_sum,
}


@pytest.fixture(params=TARGET_COMPANIES)
def result(request):
    return run(request.param, offline=True)


def test_status_ok(result):
    # ok/partial 모두 정상(보고서 생성됨). failed 만 실패로 본다.
    assert result.status != "failed", result.errors
    assert result.html


def test_schema_roundtrips(result):
    # model_dump → 재검증으로 스키마 유효성 확인
    CompanyProfile.model_validate(result.json)


def test_validation_passed(result):
    assert result.profile.validation.passed
    assert result.profile.validation.errors == []


def test_consolidation_consistent(result):
    bases = {fy.basis for fy in result.profile.financials}
    assert Basis.separate not in bases or not (bases & CONSOLIDATED)


def test_financials_four_years(result):
    assert len(result.profile.financials) == 4


def test_operating_margin_computed(result):
    for fy in result.profile.financials:
        # 영업이익이 공시된 연도만 검증(미공시 연도는 margin=None 이 정상)
        if fy.operating_margin is None:
            continue
        assert fy.operating_margin.computed
        assert fy.operating_income is not None
        # 영업이익률 = 영업이익/매출*100 재현 검증
        expected = round(fy.operating_income.value / fy.revenue.value * 100, 2)
        assert abs(fy.operating_margin.value - expected) < 0.5


def test_inference_rate_under_1pct(result):
    assert result.profile.validation.inference_rate <= 0.01


def test_employees_have_basis_and_asof(result):
    emp = result.profile.employees
    if emp.is_present:
        assert emp.basis is not None
        assert emp.as_of is not None


def test_html_has_samsung_format_sections(result):
    labels = ("설 립", "대 표", "시가총액", "지분구조", "주요사업", "직 원 수", "경영현황", "槪要")
    for label in labels:
        assert label in result.html
