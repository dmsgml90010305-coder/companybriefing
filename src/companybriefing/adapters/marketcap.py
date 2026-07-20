"""시가총액 소스 체인: naver(한국) > yahoo(전 시장) 인용.

발행주식수×종가 직접계산은 하지 않는다(액면분할·증자 시 오차 여지). 각 소스가 산출한
시가총액 '값'을 그대로 인용하고 소스를 표기한다.
  - Naver 금융: 한국 종목 시가총액. KR 우선 사용.
  - Yahoo Finance: quoteSummary(price) marketCap (crumb 인증 필요). 전 시장 커버,
    naver 실패 시 폴백.
반환값 dict: {value(원자 통화단위), method, currency}. 파서/enrich 가 억 단위로 변환.
"""

from __future__ import annotations

import re
from datetime import date
from typing import Any

import httpx

from companybriefing.core.logging import get_logger
from companybriefing.core.units import to_eok
from companybriefing.models.company import Identity, MarketCap
from companybriefing.models.sourced import Sourced

log = get_logger(__name__)

_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/125.0 Safari/537.36"
)
_QUOTE_SUMMARY = "https://query1.finance.yahoo.com/v10/finance/quoteSummary/{sym}"
_CRUMB_URL = "https://query1.finance.yahoo.com/v1/test/getcrumb"
_NAVER = "https://m.stock.naver.com/api/stock/{code}/integration"

_client: httpx.Client | None = None
_crumb: str | None = None


def _yahoo_client() -> tuple[httpx.Client, str]:
    """쿠키/crumb 를 확보한 yahoo 클라이언트(프로세스 내 캐시)."""
    global _client, _crumb
    if _client is None or _crumb is None:
        client = httpx.Client(headers={"User-Agent": _UA}, timeout=20)
        client.get("https://fc.yahoo.com/")
        _crumb = client.get(_CRUMB_URL).text.strip()
        _client = client
    return _client, _crumb


def _yahoo_symbols(identity: Identity) -> list[str]:
    t = identity.ticker or ""
    c = identity.country
    if c == "US":
        return [t]
    if c == "TW":
        return [f"{t}.TW"]
    if c == "JP":
        return [f"{t}.T"]
    if c == "KR":
        return [f"{t}.KS", f"{t}.KQ"]  # KOSPI 우선, 안되면 KOSDAQ
    return [t]


def fetch_yahoo_market_cap(identity: Identity) -> dict[str, Any] | None:
    try:
        client, crumb = _yahoo_client()
    except httpx.HTTPError as exc:
        log.warning("yahoo crumb 실패: %s", exc)
        return None
    for sym in _yahoo_symbols(identity):
        try:
            r = client.get(
                _QUOTE_SUMMARY.format(sym=sym), params={"modules": "price", "crumb": crumb}
            )
            if r.status_code != 200:
                continue
            price = r.json()["quoteSummary"]["result"][0]["price"]
            mc = (price.get("marketCap") or {}).get("raw")
            cur = price.get("currency")
            if mc and cur:
                out: dict[str, Any] = {"value": float(mc), "currency": str(cur), "method": "yahoo"}
                px = (price.get("regularMarketPrice") or {}).get("raw")
                if px is not None:
                    out["price"] = float(px)
                return out
        except (httpx.HTTPError, KeyError, IndexError, TypeError):
            continue
    return None


def fetch_naver_market_cap(identity: Identity) -> dict[str, Any] | None:
    """네이버 금융 시가총액(한국 보조). marketValue 는 '1,490조 8,010억' 형식."""
    if identity.country != "KR" or not identity.ticker:
        return None
    try:
        r = httpx.get(
            _NAVER.format(code=identity.ticker), headers={"User-Agent": _UA}, timeout=20
        )
        if r.status_code != 200:
            return None
        infos = {i.get("code"): i.get("value") for i in r.json().get("totalInfos", [])}
        won = _parse_kr_amount(str(infos.get("marketValue", "")))
        if won is None:
            return None
        result: dict[str, Any] = {"value": won, "currency": "KRW", "method": "naver"}
        px = str(infos.get("closePrice", "")).replace(",", "")
        if px:
            try:
                result["price"] = float(px)
            except ValueError:
                pass
        return result
    except (httpx.HTTPError, ValueError, KeyError):
        return None


def fetch_market_cap(identity: Identity) -> dict[str, Any] | None:
    """우선순위: (KR: naver) → yahoo."""
    for fetch in (
        fetch_naver_market_cap,  # KR 만 반환, 그 외 None
        fetch_yahoo_market_cap,
    ):
        result = fetch(identity)
        if result is not None:
            log.info("시가총액 소스: %s (%s)", result["method"], identity.name)
            return result
    return None


def resolve_market_cap(identity: Identity) -> MarketCap | None:
    """시총 소스를 조회해 MarketCap 모델(억 단위)로 반환. 없으면 None(미공시)."""
    raw = fetch_market_cap(identity)
    if raw is None:
        return None
    value_eok, unit = to_eok(raw["value"], raw["currency"])
    method = raw["method"]
    price = raw.get("price")
    return MarketCap(
        value=Sourced[float](value=value_eok, source_id=f"market:{method}"),
        method=method,
        currency=raw["currency"],
        unit=unit,
        price=(
            Sourced[float](value=float(price), source_id=f"market:{method}", as_of=date.today())
            if price is not None
            else None
        ),
    )


def market_cap_source_url(method: str, identity: Identity) -> str | None:
    """시총 출처 참고 링크. yahoo는 조회 성공 심볼을 추적하지 않아 첫 후보 심볼로 근사한다."""
    if method == "naver" and identity.country == "KR" and identity.ticker:
        return f"https://finance.naver.com/item/main.naver?code={identity.ticker}"
    if method == "yahoo":
        symbols = _yahoo_symbols(identity)
        if symbols:
            return f"https://finance.yahoo.com/quote/{symbols[0]}"
    return None


def _parse_kr_amount(text: str) -> float | None:
    """'1,490조 8,010억' → 원(KRW) 정수. 조=1e12, 억=1e8."""
    text = text.replace(",", "").strip()
    total = 0.0
    matched = False
    m_jo = re.search(r"(\d+(?:\.\d+)?)\s*조", text)
    if m_jo:
        total += float(m_jo.group(1)) * 1e12
        matched = True
    m_eok = re.search(r"(\d+(?:\.\d+)?)\s*억", text)
    if m_eok:
        total += float(m_eok.group(1)) * 1e8
        matched = True
    return total if matched else None
