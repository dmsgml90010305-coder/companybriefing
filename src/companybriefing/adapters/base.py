"""SourceAdapter Protocol (ADR-001) + 공통 오프라인 로더.

각 국가 어댑터는 이 Protocol을 구현하고 registry에 등록된다.

fetch_disclosures 는 정규화된 '팩트(facts)' 문서 묶음(RawBundle)을 반환한다.
  - offline=True : fixtures/cache 에서 로드 (네트워크 없음, 결정론적)
  - offline=False: 실제 공시 API 호출 후 캐시에 저장, 실패 시 캐시 폴백

정규화 facts payload 스키마 (RawDocument.payload):
  identity, establishment{date}, representative{name,title},
  ownership[{name,stake_pct}], ownership_as_of,
  employees{count,basis,as_of},
  financials[{fiscal_year,revenue,operating_income,net_income,currency,basis}],
  business[{name,revenue,revenue_pct,basis}], business_basis,
  market_cap{value,method,shares_outstanding,price,currency},
  shares_outstanding, price
모든 금액은 원자 단위(원/달러/엔 등). 억 변환은 파서/단위 레이어가 수행.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol, runtime_checkable

from companybriefing.core.logging import get_logger
from companybriefing.models.company import Identity
from companybriefing.models.enums import SourceType
from companybriefing.models.raw import RawBundle, RawDocument

log = get_logger(__name__)

# fixtures 우선 탐색 경로 (테스트/오프라인)
FIXTURES_DIR = Path("tests") / "fixtures"


@runtime_checkable
class SourceAdapter(Protocol):
    country: str
    source_type: SourceType

    def resolve(self, company_name: str) -> Identity | None: ...

    def fetch_disclosures(
        self, identity: Identity, *, offline: bool = False, force_online: bool = False
    ) -> RawBundle: ...


def load_fixture_bundle(country: str, registry_id: str) -> RawBundle | None:
    """tests/fixtures/<country>/<registry_id>.json 에서 정규화 facts 문서를 로드."""
    path = FIXTURES_DIR / country / f"{registry_id}.json"
    if not path.exists():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    now = datetime.now(UTC)
    docs = [
        RawDocument(
            source_type=SourceType(doc["source_type"]),
            doc_id=doc.get("doc_id", f"{registry_id}-{i}"),
            url=doc.get("url"),
            retrieved_at=now,
            payload=doc.get("payload", {}),
        )
        for i, doc in enumerate(data.get("documents", []))
    ]
    return RawBundle(documents=docs, fetched_at=now)
