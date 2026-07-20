"""공용 열거형."""

from __future__ import annotations

from enum import StrEnum


class Basis(StrEnum):
    """재무/직원/제품 수치의 산정 기준. 연결 우선, 혼용 금지 (ADR-004)."""

    consolidated = "consolidated"  # 연결
    separate = "separate"  # 별도
    consolidated_total = "consolidated_total"  # 연결 총원(직원수)
    consolidated_subsidiary_sum = "consolidated_sum"  # 연결 종속회사 합산(직원수)


# 직원수 basis 우선순위 (요구사항: ① 연결 총원 ② 연결 종속 합산 ③ 별도)
EMPLOYEE_BASIS_PRIORITY: tuple[Basis, ...] = (
    Basis.consolidated_total,
    Basis.consolidated_subsidiary_sum,
    Basis.separate,
)


class Unit(StrEnum):
    eok_krw = "억원"
    eok_usd = "억달러"
    eok_jpy = "억엔"
    eok_twd = "억TWD"
    person = "명"
    pct = "%"


class SourceType(StrEnum):
    """공시 소스 종류. 충돌 시 아래 SOURCE_PRIORITY 순으로 최상위 1개만 채택 (ADR-005)."""

    DART = "DART"
    SEC = "SEC"
    EDINET = "EDINET"
    MOPS = "MOPS"
    ANNUAL = "AnnualReport"
    IR = "IR"
    ESG = "ESG"
    YAHOO = "Yahoo"
    NAVER = "Naver"
    OTHER = "Other"


# 데이터 충돌 우선순위 (낮은 index = 높은 우선순위)
SOURCE_PRIORITY: dict[SourceType, int] = {
    SourceType.DART: 0,
    SourceType.SEC: 1,
    SourceType.EDINET: 2,
    SourceType.MOPS: 2,  # 대만 1차 공식 소스 (EDINET과 동급 공식 공시)
    SourceType.ANNUAL: 3,
    SourceType.IR: 4,
    SourceType.ESG: 5,
    SourceType.OTHER: 9,
    # 시총 전용 보조 소스 (검증/폴백용)
    SourceType.YAHOO: 7,
    SourceType.NAVER: 8,
}


def source_rank(source_type: SourceType) -> int:
    return SOURCE_PRIORITY.get(source_type, 99)


# 지원 국가 (중국 CN은 플러그인 자리만, 미구현)
SUPPORTED_COUNTRIES: tuple[str, ...] = ("KR", "US", "JP", "TW")
