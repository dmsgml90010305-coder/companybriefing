"""표준 JSON 모델 — CompanyProfile aggregate. Pydantic이 JSON Schema의 SSOT (docs/ERD.md)."""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

from companybriefing.models.enums import Basis, Unit
from companybriefing.models.sourced import Sourced, SourceRef

Country = Literal["KR", "US", "JP", "TW", "CN"]


class Identity(BaseModel):
    """회사 식별 정보. 국가·등록식별자 포함."""

    name: str
    name_local: str | None = None
    name_en: str | None = None
    country: Country
    ticker: str | None = None
    exchange: str | None = None
    registry_id: str | None = None  # corp_code / CIK / EDINET code / 통일번호
    industry: str | None = None


class Shareholder(BaseModel):
    name: Sourced[str]
    stake_pct: Sourced[float]


class Segment(BaseModel):
    """주요 사업 부문. revenue_pct < 1% 는 검증 단계에서 '기타'로 합산."""

    name: Sourced[str]
    revenue: Sourced[float] | None = None
    revenue_pct: Sourced[float]


class FiscalYear(BaseModel):
    """연도별 연결 재무. 최근 4개년, basis=consolidated 로 일관."""

    fiscal_year: int
    revenue: Sourced[float]
    # 공시에 영업이익 항목이 없으면(예: 일부 SEC 파일러) 미공시로 남긴다. 추정하지 않는다.
    operating_income: Sourced[float] | None = None
    operating_margin: Sourced[float] | None = None  # computed=True (영업이익/매출*100)
    net_income: Sourced[float] | None = None
    currency: str
    unit: Unit
    basis: Basis = Basis.consolidated


class MarketCap(BaseModel):
    """시가총액. 우선순위: naver(한국) > yahoo(전 시장) 인용(소스 표기).

    발행주식수×종가 직접계산은 하지 않는다(액면분할·증자 시 오차). 값은 소스가 산출한 값을 인용한다.
    """

    value: Sourced[float]
    method: Literal["yahoo", "naver"]
    currency: str
    unit: Unit
    price: Sourced[float] | None = None  # 표시용 현재가(주가). 시총 계산에는 쓰지 않음.


class ValidationIssue(BaseModel):
    code: str
    severity: Literal["error", "warning"]
    field: str
    message: str


class ValidationReport(BaseModel):
    passed: bool = True
    consolidation_basis: Basis = Basis.consolidated
    issues: list[ValidationIssue] = Field(default_factory=list)
    inference_rate: float = 0.0  # LLM post-check로 측정, 목표 ≤ 1%

    @property
    def errors(self) -> list[ValidationIssue]:
        return [i for i in self.issues if i.severity == "error"]

    @property
    def warnings(self) -> list[ValidationIssue]:
        return [i for i in self.issues if i.severity == "warning"]


class CompanyProfile(BaseModel):
    """aggregate root — 파이프라인 전 구간에서 이 모델을 주고받는다."""

    schema_version: str = "1.0"
    identity: Identity
    headquarters: Sourced[str] = Field(default_factory=Sourced[str].undisclosed)  # 본사 소재지
    establishment: Sourced[date] = Field(default_factory=Sourced[date].undisclosed)
    representative: Sourced[str] = Field(default_factory=Sourced[str].undisclosed)  # 추론 금지
    ownership: list[Shareholder] = Field(default_factory=list)
    ownership_as_of: date | None = None
    market_cap: MarketCap | None = None
    business: list[Segment] = Field(default_factory=list)
    business_basis: Literal["product", "product_revenue", "segment"] | None = None
    employees: Sourced[int] = Field(default_factory=Sourced[int].undisclosed)
    financials: list[FiscalYear] = Field(default_factory=list)
    sources: list[SourceRef] = Field(default_factory=list)
    validation: ValidationReport = Field(default_factory=ValidationReport)
