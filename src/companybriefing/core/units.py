"""단위·통화 정규화 (ADR-006).

내부 저장은 원자 단위(raw amount + currency). 출력 시 억(1e8) 단위로 변환한다.
  - KRW → 억원, USD → 억달러, JPY → 억엔
환산은 결정론적 함수이며 LLM은 개입하지 않는다.
환율 변환은 하지 않는다(통화 간 임의 환산은 추정에 해당하므로 금지). 통화별로 억 단위만 맞춘다.
"""

from __future__ import annotations

from companybriefing.core.errors import PipelineError
from companybriefing.models.enums import Unit

_EOK = 100_000_000  # 1억

_CURRENCY_TO_UNIT: dict[str, Unit] = {
    "KRW": Unit.eok_krw,
    "USD": Unit.eok_usd,
    "JPY": Unit.eok_jpy,
    "TWD": Unit.eok_twd,
}


class UnitError(PipelineError):
    error_code = "E_UNIT"


def unit_for_currency(currency: str) -> Unit:
    """통화 코드에 대응하는 억 단위 Unit을 반환한다. 불명 통화는 error."""
    try:
        return _CURRENCY_TO_UNIT[currency.upper()]
    except KeyError as exc:
        raise UnitError(f"알 수 없는 통화 코드: {currency!r}") from exc


def to_eok(amount: float, currency: str) -> tuple[float, Unit]:
    """원자 금액을 억 단위 값과 Unit으로 변환한다.

    예) to_eok(300_670_000_000_000, "KRW") -> (3006700.0, Unit.eok_krw)
    """
    unit = unit_for_currency(currency)
    return round(amount / _EOK, 2), unit
