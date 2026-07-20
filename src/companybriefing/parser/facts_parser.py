"""facts → CompanyProfile.

국가별 원본 해석은 어댑터(_fetch_online)/fixture 단계에서 정규화 facts 로 끝난다.
파서는 소스 우선순위(conflict.pick_doc)로 문서를 골라 표준 모델로 매핑하고
금액을 억 단위로 변환한다. 추정은 하지 않는다 — 없는 값은 미공시로 남긴다.
"""

from __future__ import annotations

from datetime import date
from typing import Any

from companybriefing.core.logging import get_logger
from companybriefing.core.units import to_eok
from companybriefing.models.company import (
    CompanyProfile,
    FiscalYear,
    Identity,
    MarketCap,
    Segment,
    Shareholder,
)
from companybriefing.models.enums import Basis
from companybriefing.models.raw import RawBundle, RawDocument
from companybriefing.models.sourced import Sourced, SourceRef
from companybriefing.validator.rules.conflict import pick_doc

log = get_logger(__name__)


class FactsParser:
    def parse(self, raw: RawBundle, identity: Identity) -> CompanyProfile:
        docs = raw.documents
        profile = CompanyProfile(identity=identity)
        used: dict[str, RawDocument] = {}

        # 설립일
        doc = pick_doc(docs, lambda d: bool(d.payload.get("establishment", {}).get("date")))
        if doc is not None:
            est = _parse_date(doc.payload["establishment"]["date"])
            if est is not None:
                profile.establishment = Sourced[date](value=est, source_id=doc.doc_id)
                used[doc.doc_id] = doc

        # 본사 소재지
        doc = pick_doc(docs, lambda d: bool(d.payload.get("hq_address")))
        if doc is not None:
            profile.headquarters = Sourced[str](
                value=str(doc.payload["hq_address"]), source_id=doc.doc_id
            )
            used[doc.doc_id] = doc

        # 대표
        doc = pick_doc(docs, lambda d: bool(d.payload.get("representative", {}).get("name")))
        if doc is not None:
            profile.representative = Sourced[str](
                value=str(doc.payload["representative"]["name"]), source_id=doc.doc_id
            )
            used[doc.doc_id] = doc

        # 지분구조
        doc = pick_doc(docs, lambda d: bool(d.payload.get("ownership")))
        if doc is not None:
            profile.ownership = [
                Shareholder(
                    name=Sourced[str](value=str(sh["name"]), source_id=doc.doc_id),
                    stake_pct=Sourced[float](value=float(sh["stake_pct"]), source_id=doc.doc_id),
                )
                for sh in doc.payload["ownership"]
            ]
            profile.ownership_as_of = _parse_date(doc.payload.get("ownership_as_of"))
            used[doc.doc_id] = doc

        # 직원수
        doc = pick_doc(docs, lambda d: d.payload.get("employees", {}).get("count") is not None)
        if doc is not None:
            emp = doc.payload["employees"]
            profile.employees = Sourced[int](
                value=int(emp["count"]),
                source_id=doc.doc_id,
                as_of=_parse_date(emp.get("as_of")),
                basis=_parse_basis(emp.get("basis")),
            )
            used[doc.doc_id] = doc

        # 재무 (최근 4개년, 연결)
        doc = pick_doc(docs, lambda d: bool(d.payload.get("financials")))
        if doc is not None:
            profile.financials = _parse_financials(doc)
            used[doc.doc_id] = doc

        # 주요사업
        doc = pick_doc(docs, lambda d: bool(d.payload.get("business")))
        if doc is not None:
            profile.business = _parse_segments(doc)
            profile.business_basis = doc.payload.get("business_basis")
            used[doc.doc_id] = doc

        # 시가총액
        mc = _parse_market_cap(docs, used)
        if mc is not None:
            profile.market_cap = mc

        profile.sources = [
            SourceRef(
                source_id=d.doc_id,
                source_type=d.source_type,
                url=d.url,
                retrieved_at=d.retrieved_at,
            )
            for d in used.values()
        ]
        return profile


def _parse_financials(doc: RawDocument) -> list[FiscalYear]:
    years: list[FiscalYear] = []
    for row in doc.payload["financials"]:
        currency = str(row["currency"])
        rev_atomic = float(row["revenue"])
        rev_eok, unit = to_eok(rev_atomic, currency)
        net = row.get("net_income")

        # 영업이익이 공시에 있으면 억 변환 + 영업이익률 계산, 없으면 미공시(추정 금지).
        op_raw = row.get("operating_income")
        op_income: Sourced[float] | None = None
        op_margin: Sourced[float] | None = None
        if op_raw is not None:
            op_atomic = float(op_raw)
            op_eok, _ = to_eok(op_atomic, currency)
            margin = round(op_atomic / rev_atomic * 100, 2) if rev_atomic else 0.0
            op_income = Sourced[float](
                value=op_eok, source_id=doc.doc_id, basis=Basis.consolidated
            )
            op_margin = Sourced[float](
                value=margin, source_id=doc.doc_id, basis=Basis.consolidated, computed=True
            )

        years.append(
            FiscalYear(
                fiscal_year=int(row["fiscal_year"]),
                revenue=Sourced[float](
                    value=rev_eok, source_id=doc.doc_id, basis=Basis.consolidated
                ),
                operating_income=op_income,
                operating_margin=op_margin,
                net_income=(
                    Sourced[float](value=to_eok(float(net), currency)[0], source_id=doc.doc_id)
                    if net is not None
                    else None
                ),
                currency=currency,
                unit=unit,
                basis=_parse_basis(row.get("basis")) or Basis.consolidated,
            )
        )
    years.sort(key=lambda y: y.fiscal_year, reverse=True)
    return years[:4]


def _parse_segments(doc: RawDocument) -> list[Segment]:
    segs: list[Segment] = []
    for s in doc.payload["business"]:
        rev = s.get("revenue")
        currency = s.get("currency", "KRW")
        segs.append(
            Segment(
                name=Sourced[str](value=str(s["name"]), source_id=doc.doc_id),
                revenue=(
                    Sourced[float](value=to_eok(float(rev), currency)[0], source_id=doc.doc_id)
                    if rev is not None
                    else None
                ),
                revenue_pct=Sourced[float](
                    value=float(s["revenue_pct"]), source_id=doc.doc_id
                ),
            )
        )
    return segs


def _parse_market_cap(docs: list[RawDocument], used: dict[str, RawDocument]) -> MarketCap | None:
    """facts 의 시총 값을 그대로 인용(계산하지 않음). 없으면 None → 온라인 enrich 로 보강."""
    doc = pick_doc(docs, lambda d: bool(d.payload.get("market_cap")))
    if doc is None:
        return None
    mc = doc.payload["market_cap"]
    currency = str(mc["currency"])
    value_eok, unit = to_eok(float(mc["value"]), currency)
    used[doc.doc_id] = doc
    return MarketCap(
        value=Sourced[float](value=value_eok, source_id=doc.doc_id),
        method=mc["method"],
        currency=currency,
        unit=unit,
    )


def _parse_date(value: Any) -> date | None:
    if not value:
        return None
    try:
        return date.fromisoformat(str(value))
    except ValueError:
        return None


def _parse_basis(value: Any) -> Basis | None:
    if not value:
        return None
    try:
        return Basis(str(value))
    except ValueError:
        return None
