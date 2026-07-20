"""profile → 표시용 뷰(ProfileView). 삼성전자 기업개요(槪要) 양식에 맞춘 표시 문자열 생성.

원칙: 값이 없으면 '미공시'. 연혁·대표 약력·시황 코멘트 등 공시에 없는 서술은 만들지 않는다.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from companybriefing.models.company import CompanyProfile, FiscalYear
from companybriefing.models.enums import Basis, SourceType, Unit
from companybriefing.models.sourced import Sourced, SourceRef

UNDISCLOSED = "미공시"

_BASIS_LABEL = {
    Basis.consolidated: "연결",
    Basis.separate: "별도",
    Basis.consolidated_total: "연결 총원",
    Basis.consolidated_subsidiary_sum: "연결 종속 합산",
}

_SOURCE_LABEL = {
    SourceType.DART: "DART(전자공시)",
    SourceType.SEC: "SEC EDGAR",
    SourceType.EDINET: "EDINET",
    SourceType.MOPS: "MOPS",
    SourceType.ANNUAL: "사업보고서",
    SourceType.IR: "IR",
    SourceType.ESG: "ESG",
    SourceType.YAHOO: "Yahoo Finance",
    SourceType.NAVER: "네이버 금융",
    SourceType.OTHER: "기타",
}

# 억 단위 표시(경영현황 헤더/시가총액)
_EOK_LABEL = {
    Unit.eok_krw: "億원",
    Unit.eok_usd: "億달러",
    Unit.eok_jpy: "億엔",
    Unit.eok_twd: "億TWD",
}
# 주가 단위(통화)
_PRICE_UNIT = {"KRW": "원", "USD": "달러", "JPY": "엔", "TWD": "TWD"}
_MARKET_NOTE = {
    "yahoo": "Yahoo Finance 인용값",
    "naver": "네이버 금융 인용값",
}


@dataclass
class Src:
    """값 하나의 출처 표시 정보 — 호버 툴팁 텍스트 + (있으면) 원문 링크."""

    label: str
    url: str | None
    as_of: str | None = None


@dataclass
class FinCell:
    text: str
    src: Src | None = None


@dataclass
class FinRow:
    label: str
    cells: list[FinCell]


@dataclass
class ShareholderRow:
    name: str
    pct: str
    src: Src | None = None


@dataclass
class SegmentRow:
    name: str
    src: Src | None = None


@dataclass
class ProfileView:
    name: str
    country: str
    ticker: str
    industry: str
    updated_at: str
    establishment: str
    establishment_src: Src | None
    headquarters: str | None
    headquarters_src: Src | None
    representative: str
    representative_src: Src | None
    samsung_note: str | None
    ownership_rows: list[ShareholderRow]
    market_cap: str
    market_cap_src: Src | None
    price: str | None
    price_src: Src | None
    price_date: str | None
    market_cap_note: str | None
    segment_rows: list[SegmentRow]
    listing: str
    employees: str
    employees_src: Src | None
    fin_unit: str
    fin_years: list[str] = field(default_factory=list)
    fin_rows: list[FinRow] = field(default_factory=list)


def _eok(value: float | None) -> str:
    if value is None:
        return UNDISCLOSED
    return f"{int(value):,}" if value == int(value) else f"{value:,.1f}"


def _pct(value: float | None) -> str:
    if value is None:
        return UNDISCLOSED
    return f"{value:g}%"


def _source_map(profile: CompanyProfile) -> dict[str, SourceRef]:
    return {s.source_id: s for s in profile.sources}


def _src(sourced: Sourced[Any] | None, source_map: dict[str, SourceRef]) -> Src | None:
    if sourced is None or not sourced.source_id:
        return None
    ref = source_map.get(sourced.source_id)
    if ref is None:
        return None
    label = _SOURCE_LABEL.get(ref.source_type, ref.source_type.value)
    as_of = sourced.as_of.isoformat() if sourced.as_of else None
    return Src(label=label, url=ref.url, as_of=as_of)


def build_view(profile: CompanyProfile) -> ProfileView:
    ident = profile.identity
    smap = _source_map(profile)

    # 설립: '75年 형식
    if profile.establishment.is_present and profile.establishment.value:
        yy = profile.establishment.value.year % 100
        establishment = f"'{yy:02d}年"
    else:
        establishment = UNDISCLOSED
    headquarters = (
        profile.headquarters.value
        if profile.headquarters.is_present and profile.headquarters.value
        else None
    )

    representative = (
        profile.representative.value
        if profile.representative.is_present and profile.representative.value
        else UNDISCLOSED
    )

    ownership_rows = [
        ShareholderRow(
            name=sh.name.value,
            pct=_pct(sh.stake_pct.value),
            src=_src(sh.stake_pct, smap),
        )
        for sh in profile.ownership
        if sh.name.value
    ]

    market_cap, market_cap_src, price, price_src, price_date, market_cap_note = _market_cap_view(
        profile, smap
    )

    segment_rows = [
        SegmentRow(name=seg.name.value, src=_src(seg.name, smap))
        for seg in profile.business
        if seg.name.value
    ]
    exch = ident.exchange or UNDISCLOSED
    listing = f"{exch} 상장 (종목코드 : {ident.ticker})" if ident.ticker else UNDISCLOSED

    if profile.employees.is_present:
        emp = profile.employees
        basis = _BASIS_LABEL.get(emp.basis, "") if emp.basis else ""
        asof = emp.as_of.strftime("'%y.%m月 기준") if emp.as_of else ""
        note = " / ".join(x for x in (basis, asof) if x)
        employees = f"{emp.value:,}名" + (f" ({note})" if note else "")
    else:
        employees = UNDISCLOSED

    fin_unit, fin_years, fin_rows = _financial_table(profile.financials, smap)

    return ProfileView(
        name=ident.name,
        country=ident.country,
        ticker=ident.ticker or UNDISCLOSED,
        industry=ident.industry or UNDISCLOSED,
        updated_at=datetime.now().strftime("%Y-%m-%d %H:%M"),
        establishment=establishment,
        establishment_src=_src(profile.establishment, smap),
        headquarters=headquarters,
        headquarters_src=_src(profile.headquarters, smap),
        representative=representative,
        representative_src=_src(profile.representative, smap),
        samsung_note=_samsung_note(profile),
        ownership_rows=ownership_rows,
        market_cap=market_cap,
        market_cap_src=market_cap_src,
        price=price,
        price_src=price_src,
        price_date=price_date,
        market_cap_note=market_cap_note,
        segment_rows=segment_rows,
        listing=listing,
        employees=employees,
        employees_src=_src(profile.employees, smap),
        fin_unit=fin_unit,
        fin_years=fin_years,
        fin_rows=fin_rows,
    )


def _samsung_note(profile: CompanyProfile) -> str | None:
    """삼성전자 사내 활용 — 대상 기업의 '공시된' 데이터에 삼성이 등장하면 부각(추정 금지).

    출처 없는 삼성 관계(고객·협력사 등)는 만들지 않는다. 지분구조에 삼성 계열이
    있을 때만 강조 노트를 단다.
    """
    ident = profile.identity
    if any(k in (ident.name or "") for k in ("삼성", "Samsung")):
        return None  # 대상이 삼성 자신 — 별도 노트 불필요
    hits = [
        f"{sh.name.value} {_pct(sh.stake_pct.value)}"
        for sh in profile.ownership
        if sh.name.value and any(k in sh.name.value for k in ("삼성", "Samsung"))
    ]
    if hits:
        return "삼성 계열 주주: " + ", ".join(hits)
    return None


def _market_cap_view(
    profile: CompanyProfile, smap: dict[str, SourceRef]
) -> tuple[str, Src | None, str | None, Src | None, str | None, str | None]:
    mc = profile.market_cap
    if mc is None or not mc.value.is_present:
        return UNDISCLOSED, None, None, None, None, None
    unit = _EOK_LABEL.get(mc.unit, mc.unit.value)
    value = f"{_eok(mc.value.value)}{unit}"
    value_src = _src(mc.value, smap)
    price = price_date = None
    price_src = None
    if mc.price and mc.price.is_present and mc.price.value is not None:
        punit = _PRICE_UNIT.get(mc.currency, mc.currency)
        price = f"{mc.price.value:,.2f}{punit}".replace(".00", "")
        price_src = _src(mc.price, smap)
        if mc.price.as_of:
            price_date = f"{mc.price.as_of.month}/{mc.price.as_of.day}日"
    note = _MARKET_NOTE.get(mc.method)
    return value, value_src, price, price_src, price_date, note


def _financial_table(
    financials: list[FiscalYear], smap: dict[str, SourceRef]
) -> tuple[str, list[str], list[FinRow]]:
    if not financials:
        return "億원", [], []
    years_asc = sorted(financials, key=lambda y: y.fiscal_year)
    unit = _EOK_LABEL.get(years_asc[-1].unit, years_asc[-1].unit.value)
    year_labels = [f"'{y.fiscal_year % 100:02d}年" for y in years_asc]

    # 영업이익이 있으면 영업이익/영업이익률, 없으면 당기순이익/순이익률(예: 일부 SEC 파일러)
    latest = years_asc[-1]
    use_operating = latest.operating_income is not None and latest.operating_income.is_present

    rev_row = FinRow(
        "매 출",
        [FinCell(_eok(y.revenue.value), _src(y.revenue, smap)) for y in years_asc],
    )
    if use_operating:
        income_row = FinRow(
            "영업이익",
            [
                FinCell(_income(y.operating_income), _src(y.operating_income, smap))
                for y in years_asc
            ],
        )
        margin_row = FinRow(
            "(이익률)",
            [FinCell(f"({_margin(y.operating_income, y.revenue)})") for y in years_asc],
        )
    else:
        income_row = FinRow(
            "당기순이익",
            [FinCell(_income(y.net_income), _src(y.net_income, smap)) for y in years_asc],
        )
        margin_row = FinRow(
            "(이익률)",
            [FinCell(f"({_margin(y.net_income, y.revenue)})") for y in years_asc],
        )
    return unit, year_labels, [rev_row, income_row, margin_row]


def _income(sourced: object) -> str:
    val = getattr(sourced, "value", None) if sourced is not None else None
    return _eok(val)


def _margin(income: object, revenue: object) -> str:
    iv = getattr(income, "value", None) if income is not None else None
    rv = getattr(revenue, "value", None) if revenue is not None else None
    if iv is None or not rv:
        return UNDISCLOSED
    return f"{round(iv / rv * 100, 1):g}%"
