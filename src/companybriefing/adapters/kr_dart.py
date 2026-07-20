"""한국 — OpenDART 어댑터.

online: OpenDART REST API (company.json / fnlttSinglAcntAll.json).
        DART_API_KEY 필요. ticker→corp_code 매핑은 corpCode.xml(zip) 캐시로 해결.
offline: tests/fixtures/KR/<ticker>.json (정규화 facts).
"""

from __future__ import annotations

import io
import os
import zipfile
from datetime import UTC, datetime
from typing import Any
from xml.etree import ElementTree as ET

from companybriefing.adapters.common import FixtureFirstAdapter
from companybriefing.adapters.http import get_bytes, get_json
from companybriefing.core.errors import SourceUnavailableError
from companybriefing.core.logging import get_logger
from companybriefing.models.company import Identity
from companybriefing.models.enums import SourceType
from companybriefing.models.raw import RawDocument

log = get_logger(__name__)

_BASE = "https://opendart.fss.or.kr/api"
_CORP_CODE_URL = f"{_BASE}/corpCode.xml"


class DartAdapter(FixtureFirstAdapter):
    country = "KR"
    source_type = SourceType.DART

    def _api_key(self) -> str:
        key = os.environ.get("DART_API_KEY")
        if not key:
            raise SourceUnavailableError("DART_API_KEY 미설정 — 온라인 조회 불가 (fixture 필요)")
        return key

    def _corp_code_for_ticker(self, ticker: str) -> str:
        raw = get_bytes(_CORP_CODE_URL + f"?crtfc_key={self._api_key()}")
        with zipfile.ZipFile(io.BytesIO(raw)) as zf:
            xml = zf.read(zf.namelist()[0])
        root = ET.fromstring(xml)
        for item in root.iter("list"):
            if (item.findtext("stock_code") or "").strip() == ticker:
                return (item.findtext("corp_code") or "").strip()
        raise SourceUnavailableError(f"corp_code 매핑 실패: ticker={ticker}")

    def _fetch_online(self, identity: Identity) -> list[RawDocument]:
        key = self._api_key()
        corp_code = self._corp_code_for_ticker(identity.ticker or "")
        now = datetime.now(UTC)

        company = get_json(
            f"{_BASE}/company.json", params={"crtfc_key": key, "corp_code": corp_code}
        )
        facts: dict[str, Any] = {"identity": {"registry_id": corp_code}}
        if company.get("est_dt"):
            facts["establishment"] = {"date": _fmt_date(company["est_dt"])}
        if company.get("ceo_nm"):
            facts["representative"] = {"name": company["ceo_nm"], "title": "대표이사"}
        if company.get("adres"):
            facts["hq_address"] = " ".join(company["adres"].split())

        facts["financials"] = self._fetch_financials(key, corp_code)
        self._fetch_ownership(key, corp_code, facts)
        self._fetch_employees(key, corp_code, facts)

        return [
            RawDocument(
                source_type=SourceType.DART,
                doc_id=f"dart-{corp_code}",
                url="https://opendart.fss.or.kr",
                retrieved_at=now,
                payload=facts,
            )
        ]

    def _fetch_ownership(self, key: str, corp_code: str, facts: dict[str, Any]) -> None:
        """최대주주 현황(hyslrSttus). 최신 사업보고서 기준, 없으면 미공시로 남긴다."""
        this_year = datetime.now().year
        for year in range(this_year - 1, this_year - 6, -1):
            try:
                data = get_json(
                    f"{_BASE}/hyslrSttus.json",
                    params={
                        "crtfc_key": key,
                        "corp_code": corp_code,
                        "bsns_year": str(year),
                        "reprt_code": "11011",
                    },
                )
            except SourceUnavailableError:
                continue
            owners = []
            for row in data.get("list") or []:
                name = (row.get("nm") or "").strip()
                pct = _to_number(row.get("trmend_posesn_stock_qota_rt"))
                # "계"(합계) 행과 지분 0%인 특수관계인(임원 등)은 지분구조 표시에서 제외.
                if name and name not in ("계", "합계", "소계") and pct:
                    owners.append({"name": name, "stake_pct": pct})
            if owners:
                facts["ownership"] = owners
                facts["ownership_as_of"] = f"{year}-12-31"
                return

    def _fetch_employees(self, key: str, corp_code: str, facts: dict[str, Any]) -> None:
        """직원 현황(empSttus). 보고 법인 단위 수치 — 연결 총원이 아니라 별도(separate) 기준."""
        this_year = datetime.now().year
        for year in range(this_year - 1, this_year - 6, -1):
            try:
                data = get_json(
                    f"{_BASE}/empSttus.json",
                    params={
                        "crtfc_key": key,
                        "corp_code": corp_code,
                        "bsns_year": str(year),
                        "reprt_code": "11011",
                    },
                )
            except SourceUnavailableError:
                continue
            rows = data.get("list") or []
            if not rows:
                continue
            total_row = next(
                (
                    r
                    for r in rows
                    if "합계" in (r.get("fo_bbm") or "") or "합계" in (r.get("sexdstn") or "")
                ),
                None,
            )
            count = (
                _to_number(total_row.get("sm"))
                if total_row is not None
                else _sum_numbers(r.get("sm") for r in rows)
            )
            if count is not None:
                facts["employees"] = {
                    "count": int(count),
                    "basis": "separate",
                    "as_of": f"{year}-12-31",
                }
                return

    def _fetch_financials(self, key: str, corp_code: str) -> list[dict[str, Any]]:
        """최근 연결(CFS) 손익. account_id 매핑으로 매출/영업이익/순이익 추출.

        최신 사업보고서가 아직 미제출일 수 있어 5개년을 시도하고, 파서가 최근 4개년으로 정리한다.
        """
        out: list[dict[str, Any]] = []
        this_year = datetime.now().year
        for year in range(this_year - 1, this_year - 6, -1):
            try:
                data = get_json(
                    f"{_BASE}/fnlttSinglAcntAll.json",
                    params={
                        "crtfc_key": key,
                        "corp_code": corp_code,
                        "bsns_year": str(year),
                        "reprt_code": "11011",  # 사업보고서
                        "fs_div": "CFS",  # 연결
                    },
                )
            except SourceUnavailableError:
                continue
            rows = data.get("list") or []
            fy = _extract_income(rows, year)
            if fy is not None:
                out.append(fy)
            if len(out) >= 4:
                break
        return out


# XBRL account_id 기준 매칭 (연도별 한글 계정명 표기 흔들림 방지).
_ACCOUNT_IDS: dict[str, tuple[str, ...]] = {
    "revenue": ("ifrs-full_Revenue", "ifrs-full_RevenueFromContractsWithCustomers"),
    "operating_income": ("dart_OperatingIncomeLoss",),
    "net_income": ("ifrs-full_ProfitLoss",),
}
# account_id 부재 시 한글 계정명 폴백.
_ACCOUNT_NAMES: dict[str, tuple[str, ...]] = {
    "revenue": ("매출액", "수익(매출액)"),
    "operating_income": ("영업이익", "영업이익(손실)"),
    "net_income": ("당기순이익", "당기순이익(손실)"),
}


def _extract_income(rows: list[dict[str, Any]], year: int) -> dict[str, Any] | None:
    picked: dict[str, float] = {}
    for row in rows:
        aid = (row.get("account_id") or "").strip()
        name = (row.get("account_nm") or "").strip()
        for field, ids in _ACCOUNT_IDS.items():
            if field in picked:
                continue
            if aid in ids or name in _ACCOUNT_NAMES[field]:
                amount = _to_number(row.get("thstrm_amount"))
                if amount is not None:
                    picked[field] = amount
    if "revenue" not in picked or "operating_income" not in picked:
        return None
    return {
        "fiscal_year": year,
        "revenue": picked["revenue"],
        "operating_income": picked["operating_income"],
        "net_income": picked.get("net_income"),
        "currency": "KRW",
        "basis": "consolidated",
    }


def _to_number(raw: Any) -> float | None:
    if raw is None:
        return None
    try:
        return float(str(raw).replace(",", ""))
    except ValueError:
        return None


def _sum_numbers(raw_values: Any) -> float | None:
    values = [_to_number(v) for v in raw_values]
    present = [v for v in values if v is not None]
    return sum(present) if present else None


def _fmt_date(dart_date: str) -> str:
    d = dart_date.strip()
    if len(d) == 8 and d.isdigit():
        return f"{d[:4]}-{d[4:6]}-{d[6:]}"
    return d
