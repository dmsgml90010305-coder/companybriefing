"""미국 — SEC EDGAR 어댑터.

online: data.sec.gov XBRL companyfacts API (10-K 연간 손익 + 발행주식수).
        User-Agent(이메일) 필요 — SEC_USER_AGENT.
offline: tests/fixtures/US/<CIK10>.json.
CEO(DEF 14A)/설립은 companyfacts 밖 → 온라인에선 미공시로 남기고 fixture 로 보강.
"""

from __future__ import annotations

import os
from datetime import UTC, date, datetime
from typing import Any

from companybriefing.adapters.common import FixtureFirstAdapter
from companybriefing.adapters.http import get_json
from companybriefing.core.logging import get_logger
from companybriefing.models.company import Identity
from companybriefing.models.enums import SourceType
from companybriefing.models.raw import RawDocument

log = get_logger(__name__)

_FACTS_URL = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json"

# SEC data.sec.gov(Akamai)는 일부 네트워크에서 "회사명 이메일" 선언형 UA 를 403 처리한다.
# 기본값은 브라우저 UA(공개 EDGAR 데이터 접근용). 정책상 신원 선언형 UA 를 쓰려면
# SEC_USER_AGENT 환경변수로 덮어쓴다(예: 미국 IP/VPN 환경).
_DEFAULT_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/125.0 Safari/537.36"
)

_REVENUE_CONCEPTS = (
    "RevenueFromContractWithCustomerExcludingAssessedTax",
    "Revenues",
    "SalesRevenueNet",
)
_OPINCOME_CONCEPTS = ("OperatingIncomeLoss",)
_NETINCOME_CONCEPTS = ("NetIncomeLoss",)


class SecAdapter(FixtureFirstAdapter):
    country = "US"
    source_type = SourceType.SEC

    def _headers(self) -> dict[str, str]:
        ua = os.environ.get("SEC_USER_AGENT") or _DEFAULT_UA
        return {"User-Agent": ua, "Accept-Encoding": "gzip, deflate"}

    def _fetch_online(self, identity: Identity) -> list[RawDocument]:
        cik = (identity.registry_id or "").zfill(10)
        data = get_json(_FACTS_URL.format(cik=cik), headers=self._headers())
        gaap = data.get("facts", {}).get("us-gaap", {})
        dei = data.get("facts", {}).get("dei", {})

        revenue = _annual_series(gaap, _REVENUE_CONCEPTS)
        opincome = _annual_series(gaap, _OPINCOME_CONCEPTS)
        netincome = _annual_series(gaap, _NETINCOME_CONCEPTS)

        # 매출이 있는 연도를 기준으로 4개년. 영업이익은 태깅된 경우에만 채우고,
        # 없으면 None(미공시) — 일부 파일러(예: KLA)는 OperatingIncomeLoss 를 태깅하지 않는다.
        financials: list[dict[str, Any]] = []
        for fy in sorted(revenue.keys(), reverse=True)[:4]:
            financials.append(
                {
                    "fiscal_year": fy,
                    "revenue": revenue[fy],
                    "operating_income": opincome.get(fy),
                    "net_income": netincome.get(fy),
                    "currency": "USD",
                    "basis": "consolidated",
                }
            )

        facts: dict[str, Any] = {"financials": financials}
        shares = _latest_shares(dei)
        if shares is not None:
            facts["shares_outstanding"] = shares

        return [
            RawDocument(
                source_type=SourceType.SEC,
                doc_id=f"sec-{cik}",
                url=f"https://www.sec.gov/cgi-bin/browse-edgar?CIK={cik}",
                retrieved_at=datetime.now(UTC),
                payload=facts,
            )
        ]


_ANNUAL_MIN_DAYS = 350  # 연간 기간(약 1년) 판별. 10-K 안의 분기 비교치를 배제한다.


def _annual_series(gaap: dict[str, Any], concepts: tuple[str, ...]) -> dict[int, float]:
    """10-K 의 '연간' 손익을 {회계연도: 값}으로 병합. concepts 는 우선순위 순.

    주의 1: 10-K 파일에는 같은 fy/fp=FY 로 태깅된 분기 비교치가 함께 들어있어
      fy 로 키를 잡으면 충돌한다. 기간(start~end) 길이가 ~1년인 항목만 채택하고
      회계연도 종료일(end)의 연도로 키를 잡는다.
    주의 2: 기업이 연도에 따라 서로 다른 매출 concept 를 쓰는 경우가 있어(예: Teradyne),
      첫 매칭 concept 만 쓰면 최근 연도를 놓친다. 모든 concept 를 병합하되
      같은 연도는 우선순위(먼저 오는 concept)가 이긴다.
    """
    out: dict[int, float] = {}
    for concept in concepts:
        node = gaap.get(concept)
        if not node:
            continue
        usd = node.get("units", {}).get("USD")
        if not usd:
            continue
        for item in usd:
            if item.get("form") != "10-K":
                continue
            start, end = item.get("start"), item.get("end")
            if not start or not end:
                continue
            s, e = date.fromisoformat(start), date.fromisoformat(end)
            if (e - s).days < _ANNUAL_MIN_DAYS:
                continue
            out.setdefault(e.year, float(item["val"]))  # 우선순위 높은 concept 가 이김
    return out


def _latest_shares(dei: dict[str, Any]) -> float | None:
    node = dei.get("EntityCommonStockSharesOutstanding")
    if not node:
        return None
    shares = node.get("units", {}).get("shares")
    if not shares:
        return None
    latest = max(shares, key=lambda x: x.get("end", ""))
    return float(latest["val"])
