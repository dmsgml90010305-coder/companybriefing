"""단위 규칙/검증 테스트 — 추론 금지, 미공시, 혼용 금지, 단위 변환, 미지원 국가."""

from __future__ import annotations

import pytest

from companybriefing.core.errors import (
    CountryUnsupportedError,
    ResolutionError,
    ValidationError,
)
from companybriefing.core.units import UnitError, to_eok
from companybriefing.models.company import (
    CompanyProfile,
    FiscalYear,
    Identity,
)
from companybriefing.models.enums import Basis, Unit
from companybriefing.models.sourced import Sourced
from companybriefing.pipeline import run
from companybriefing.report.formatting import UNDISCLOSED, build_view
from companybriefing.resolver.resolver import DirectoryResolver
from companybriefing.validator.validator import Validator


def _fy(year, rev, op, basis=Basis.consolidated):
    return FiscalYear(
        fiscal_year=year,
        revenue=Sourced[float](value=rev, basis=basis),
        operating_income=Sourced[float](value=op, basis=basis),
        operating_margin=Sourced[float](value=round(op / rev * 100, 2), basis=basis, computed=True),
        currency="KRW",
        unit=Unit.eok_krw,
        basis=basis,
    )


def test_unit_conversion():
    value, unit = to_eok(300_000_000_000_000, "KRW")
    assert unit == Unit.eok_krw
    assert value == pytest.approx(3_000_000.0)


def test_unknown_currency_errors():
    with pytest.raises(UnitError):
        to_eok(100, "EUR")


def test_consolidation_mixing_hard_fails():
    profile = CompanyProfile(identity=Identity(name="X", country="KR"))
    profile.financials = [
        _fy(2024, 1000, 100, Basis.consolidated),
        _fy(2023, 900, 90, Basis.separate),
    ]
    with pytest.raises(ValidationError):
        Validator().validate(profile)


def test_inference_forbidden_on_representative():
    profile = CompanyProfile(identity=Identity(name="X", country="KR"))
    profile.representative = Sourced[str](value="추정대표", computed=True)
    with pytest.raises(ValidationError):
        Validator().validate(profile)


def test_undisclosed_renders_as_label():
    profile = CompanyProfile(identity=Identity(name="무공시사", country="KR"))
    view = build_view(profile)
    assert view.representative == UNDISCLOSED
    assert view.market_cap == UNDISCLOSED
    assert view.employees == UNDISCLOSED


def test_product_mix_others_aggregation():
    profile = run("삼성전자", offline=True).profile
    names = [s.name.value for s in profile.business]
    # 하만(0.5%)은 1% 미만 → '기타'로 합산되어 별도 이름으로 남지 않음
    assert "하만" not in names
    assert "기타" in names


def test_unsupported_country_china():
    profile = CompanyProfile(identity=Identity(name="SMIC", country="CN"))
    from companybriefing.adapters import registry

    with pytest.raises(CountryUnsupportedError):
        registry.get(profile.identity.country)


def test_unknown_company_resolution_error():
    with pytest.raises(ResolutionError):
        DirectoryResolver().identify("존재하지않는회사명123")
