"""일본 — EDINET DB 어댑터 (edinetdb.jp, EDINET 공시 정규화 3rd-party API).

online: REST API (base https://edinetdb.jp/v1, X-API-Key 헤더). EDINETDB_API_KEY 필요.
  - 해석: GET /search?q={ticker} → edinet_code
  - 개요: GET /companies/{edinet_code} → founding_date, representative_name
  - 재무: GET /companies/{edinet_code}/financials?period=annual&years=4
          → fiscal_year, revenue, operating_income, net_income, basis(consolidated), currency=JPY
  직원수는 기준일(period-end)이 API 에 없어 미공시로 둔다(기준일 필수 규칙 준수).
offline: tests/fixtures/JP/<ticker>.json.
"""

from __future__ import annotations

import os
from datetime import UTC, datetime
from typing import Any

from companybriefing.adapters.common import FixtureFirstAdapter
from companybriefing.adapters.http import get_json
from companybriefing.core.errors import SourceUnavailableError
from companybriefing.core.logging import get_logger
from companybriefing.models.company import Identity
from companybriefing.models.enums import SourceType
from companybriefing.models.raw import RawDocument

log = get_logger(__name__)

_BASE = "https://edinetdb.jp/v1"


class EdinetAdapter(FixtureFirstAdapter):
    country = "JP"
    source_type = SourceType.EDINET

    def _headers(self) -> dict[str, str]:
        key = os.environ.get("EDINETDB_API_KEY")
        if not key:
            raise SourceUnavailableError(
                "EDINETDB_API_KEY 미설정 — 온라인 조회 불가 (fixture 필요)"
            )
        return {"X-API-Key": key}

    def _resolve_edinet_code(self, identity: Identity) -> str:
        data = get_json(
            f"{_BASE}/search",
            params={"q": identity.ticker or identity.name, "limit": 1},
            headers=self._headers(),
        )
        rows = data.get("data") or []
        if not rows or not rows[0].get("edinet_code"):
            raise SourceUnavailableError(f"EDINET DB 에서 회사 식별 실패: {identity.ticker}")
        code: str = rows[0]["edinet_code"]
        return code

    def _fetch_online(self, identity: Identity) -> list[RawDocument]:
        headers = self._headers()
        ec = self._resolve_edinet_code(identity)

        facts: dict[str, Any] = {}
        company = get_json(f"{_BASE}/companies/{ec}", headers=headers)
        cd = company.get("data") or company
        if cd.get("founding_date"):
            facts["establishment"] = {"date": cd["founding_date"]}
        if cd.get("representative_name"):
            facts["representative"] = {"name": cd["representative_name"]}
        if cd.get("hq_address"):
            facts["hq_address"] = cd["hq_address"]

        fin = get_json(
            f"{_BASE}/companies/{ec}/financials",
            params={"period": "annual", "years": 4},
            headers=headers,
        )
        facts["financials"] = _financials(fin.get("data") or [])

        return [
            RawDocument(
                source_type=SourceType.EDINET,
                doc_id=f"edinetdb-{ec}",
                url=f"https://edinetdb.jp/companies/{ec}",
                retrieved_at=datetime.now(UTC),
                payload=facts,
            )
        ]


def _financials(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for row in rows:
        if row.get("revenue") is None or row.get("fiscal_year") is None:
            continue
        basis = "consolidated" if row.get("basis") == "consolidated" else "separate"
        out.append(
            {
                "fiscal_year": int(row["fiscal_year"]),
                "revenue": float(row["revenue"]),
                "operating_income": (
                    float(row["operating_income"])
                    if row.get("operating_income") is not None
                    else None
                ),
                "net_income": (
                    float(row["net_income"]) if row.get("net_income") is not None else None
                ),
                "currency": "JPY",
                "basis": basis,
            }
        )
    return out
