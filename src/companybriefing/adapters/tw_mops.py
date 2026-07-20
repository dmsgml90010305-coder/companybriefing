"""대만 — MOPS(公開資訊觀測站) 어댑터.

online: 신 MOPS JSON API (`/mops/api/t164sb04`, 綜合損益表/연결·별도 손익).
  - JSON body POST: {companyId, dataType, season=4(연간), year=民國(ROC)}
  - dataType 2=合併(연결), 1=個別(별도). 연결 우선, 없으면 별도(혼용 금지 위해 basis 고정).
  - 한 번 호출에 당기+전기 2개년 → ROC 2개 연도 호출로 4개년.
  - 금액 단위 千元 → ×1000 = TWD.
offline: tests/fixtures/TW/<ticker>.json.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from companybriefing.adapters.common import FixtureFirstAdapter
from companybriefing.adapters.http import post_json
from companybriefing.core.logging import get_logger
from companybriefing.models.company import Identity
from companybriefing.models.enums import SourceType
from companybriefing.models.raw import RawDocument

log = get_logger(__name__)

_API = "https://mops.twse.com.tw/mops/api/t164sb04"
_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/125.0 Safari/537.36"
)
_ROC_OFFSET = 1911  # 西元 = 民國 + 1911
_THOUSAND = 1000  # 千元 → 元

# reportList 계정명 → facts 필드
_REVENUE = "營業收入合計"
_OPERATING = "營業利益（損失）"
_NET = "本期淨利（淨損）"
# dataType → basis
_DATATYPES: tuple[tuple[str, str], ...] = (("2", "consolidated"), ("1", "separate"))


class MopsAdapter(FixtureFirstAdapter):
    country = "TW"
    source_type = SourceType.MOPS

    def _query(self, co_id: str, data_type: str, roc_year: int) -> dict[str, Any] | None:
        body = {
            "companyId": co_id,
            "dataType": data_type,
            "season": "4",
            "year": str(roc_year),
            "subsidiaryCompanyId": "",
            "ifrs": "Y",
        }
        data = post_json(
            _API, json_body=body, headers={"User-Agent": _UA, "Content-Type": "application/json"}
        )
        if data.get("code") == 200 and data.get("result"):
            result: dict[str, Any] = data["result"]
            return result
        return None

    def _fetch_online(self, identity: Identity) -> list[RawDocument]:
        co_id = identity.ticker or ""
        roc_now = datetime.now().year - _ROC_OFFSET

        # basis 고정: 최신 연도로 연결 → 별도 순 시도, 성공한 basis 로 전체 수집(혼용 금지).
        chosen_type: str | None = None
        chosen_basis = "consolidated"
        for dtype, basis in _DATATYPES:
            for roc in range(roc_now, roc_now - 3, -1):
                if self._query(co_id, dtype, roc) is not None:
                    chosen_type, chosen_basis = dtype, basis
                    break
            if chosen_type is not None:
                break
        if chosen_type is None:
            # 상장폐지/자회사 편입 등으로 개별 공시가 없는 경우(예: SPIL은 ASE에 편입).
            # 하드 실패 대신 재무 미공시로 남겨 부분 보고서를 생성한다(fail-soft).
            log.warning("MOPS 손익 데이터 없음 → 재무 미공시: %s", co_id)
            return [
                RawDocument(
                    source_type=SourceType.MOPS,
                    doc_id=f"mops-{co_id}",
                    url=f"https://mops.twse.com.tw/mops/#/web/t164sb04?companyId={co_id}",
                    retrieved_at=datetime.now(UTC),
                    payload={"financials": []},
                )
            ]

        # 당기+전기 병합으로 최근 4개년.
        by_year: dict[int, dict[str, Any]] = {}
        for roc in range(roc_now, roc_now - 5, -1):
            result = self._query(co_id, chosen_type, roc)
            if result is None:
                continue
            rows = {r[0].strip(): r for r in result.get("reportList", [])}
            cur_year = roc + _ROC_OFFSET
            _add_year(by_year, rows, cur_year, col=1, basis=chosen_basis)  # 당기
            _add_year(by_year, rows, cur_year - 1, col=3, basis=chosen_basis)  # 전기
            if len(by_year) >= 4:
                break

        financials = [by_year[y] for y in sorted(by_year, reverse=True)[:4]]
        return [
            RawDocument(
                source_type=SourceType.MOPS,
                doc_id=f"mops-{co_id}",
                url=f"https://mops.twse.com.tw/mops/#/web/t164sb04?companyId={co_id}",
                retrieved_at=datetime.now(UTC),
                payload={"financials": financials},
            )
        ]


def _add_year(
    by_year: dict[int, dict[str, Any]], rows: dict[str, list[str]], year: int, col: int, basis: str
) -> None:
    if year in by_year:
        return
    rev = _num(rows.get(_REVENUE), col)
    op = _num(rows.get(_OPERATING), col)
    if rev is None or op is None:
        return
    by_year[year] = {
        "fiscal_year": year,
        "revenue": rev,
        "operating_income": op,
        "net_income": _num(rows.get(_NET), col),
        "currency": "TWD",
        "basis": basis,
    }


def _num(row: list[str] | None, col: int) -> float | None:
    if not row or col >= len(row):
        return None
    raw = (row[col] or "").replace(",", "").strip()
    if not raw:
        return None
    try:
        return float(raw) * _THOUSAND
    except ValueError:
        return None
