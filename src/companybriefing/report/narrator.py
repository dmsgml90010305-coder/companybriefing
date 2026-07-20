"""보고서 서술 생성 (ADR-002).

- ANTHROPIC_API_KEY 있으면 Claude 로 섹션 서술 생성 후 post-check(사실 대조).
- 없으면 결정론적 템플릿 문장(추론률 0). 어느 경로든 값은 profile 에서만 온다.
- post-check: 서술문의 숫자가 profile 의 허용 수치 집합에 없으면 문장 폐기 → inference_rate 반영.
"""

from __future__ import annotations

import os
import re
from typing import TYPE_CHECKING

from companybriefing.core.logging import get_logger
from companybriefing.models.company import CompanyProfile

if TYPE_CHECKING:
    from companybriefing.report.formatting import ProfileView

log = get_logger(__name__)

_MODEL = "claude-opus-4-8"
_NUMBER_RE = re.compile(r"\d[\d,]*\.?\d*")


class Narrator:
    """경영현황 코멘트(1문장)를 '우리 재무 수치'로만 생성한다.

    - 템플릿(기본): profile 값으로 결정론적 구성 → 근거 확실, inference_rate=0.
    - LLM(키 있을 때): 제공 수치로 서술 후 post-check 로 미근거 숫자 문장 폐기 → inference_rate.
    """

    def narrate(self, profile: CompanyProfile, view: ProfileView) -> dict[str, str]:
        if os.environ.get("ANTHROPIC_API_KEY"):
            try:
                comment = self._narrate_llm(profile)
                clean, rate = _post_check({"comment": comment}, _allowed_numbers(profile))
                profile.validation.inference_rate = rate
                return clean
            except Exception as exc:  # noqa: BLE001 - LLM 실패 시 안전하게 템플릿 폴백
                log.warning("LLM 서술 실패, 템플릿 폴백: %s", exc)

        profile.validation.inference_rate = 0.0
        return {"comment": self._narrate_template(profile)}

    # --- 결정론적 템플릿 (기본): profile 재무로만 구성 ---
    def _narrate_template(self, profile: CompanyProfile) -> str:
        fys = sorted(profile.financials, key=lambda y: y.fiscal_year)
        if not fys:
            return ""
        unit = _EOK_LABEL.get(fys[-1].unit.value, "億")
        latest = fys[-1]
        rev = latest.revenue.value
        if rev is None:
            return ""
        parts = [f"최근 '{latest.fiscal_year % 100:02d}年 매출 {round(rev):,}{unit}"]
        m0, mn = _op_margin(fys[0]), _op_margin(latest)
        if m0 is not None and mn is not None:
            parts.append(
                f"영업이익률 '{fys[0].fiscal_year % 100:02d}年 {m0:g}% → "
                f"'{latest.fiscal_year % 100:02d}年 {mn:g}%"
            )
        return ", ".join(parts) + "."

    # --- LLM 경로 (키 있을 때만) ---
    def _narrate_llm(self, profile: CompanyProfile) -> str:
        import anthropic

        table = "\n".join(
            f"  {fy.fiscal_year}: 매출 {fy.revenue.value}, "
            f"영업이익률 {fy.operating_margin.value if fy.operating_margin else '미공시'}"
            for fy in sorted(profile.financials, key=lambda y: y.fiscal_year)
        )
        prompt = (
            "다음은 한 기업의 연도별 연결 재무입니다. 제공된 숫자만 사용해 한국어로 "
            "1문장 경영현황 코멘트를 쓰세요. 제공되지 않은 숫자·고유명사·추정은 절대 금지.\n\n"
            f"{table}\n\n코멘트:"
        )
        client = anthropic.Anthropic()
        msg = client.messages.create(
            model=_MODEL, max_tokens=200, messages=[{"role": "user", "content": prompt}]
        )
        return "".join(b.text for b in msg.content if b.type == "text").strip()


def _op_margin(fy: object) -> float | None:
    m = getattr(fy, "operating_margin", None)
    return getattr(m, "value", None) if m is not None else None


# 억 단위 라벨(코멘트용)
_EOK_LABEL = {"억원": "億원", "억달러": "億달러", "억엔": "億엔", "억TWD": "億TWD"}


def _allowed_numbers(profile: CompanyProfile) -> set[str]:
    """서술에 등장해도 되는 숫자 토큰 집합 (profile 유래 값만)."""
    nums: set[str] = set()

    def add(value: float | int | None) -> None:
        if value is None:
            return
        nums.add(_norm(value))
        nums.add(_norm(round(float(value))))

    def add_date(d: object) -> None:
        # 공시에서 온 날짜의 연/월/일 구성요소는 허용 (다른 날짜=미근거로 폐기됨)
        if d is None:
            return
        for part in ("year", "month", "day"):
            nums.add(_norm(getattr(d, part)))

    add_date(profile.establishment.value)
    add_date(profile.ownership_as_of)
    add_date(profile.employees.as_of)
    add(profile.employees.value)
    if profile.market_cap:
        add(profile.market_cap.value.value)
    for fy in profile.financials:
        nums.add(str(fy.fiscal_year))
        add(fy.revenue.value)
        if fy.operating_income:
            add(fy.operating_income.value)
        if fy.operating_margin:
            add(fy.operating_margin.value)
        if fy.net_income:
            add(fy.net_income.value)
    for sh in profile.ownership:
        add(sh.stake_pct.value)
    for seg in profile.business:
        add(seg.revenue_pct.value)
    return nums


def _post_check(sections: dict[str, str], allowed: set[str]) -> tuple[dict[str, str], float]:
    """문장 단위로 숫자 대조. 허용되지 않은 숫자를 포함한 문장은 폐기."""
    total = 0
    dropped = 0
    result: dict[str, str] = {}
    for key, text in sections.items():
        kept: list[str] = []
        for sentence in _split_sentences(text):
            total += 1
            if _sentence_ok(sentence, allowed):
                kept.append(sentence)
            else:
                dropped += 1
                log.info("서술 폐기(미근거 숫자): %s", sentence)
        result[key] = " ".join(kept).strip()
    rate = (dropped / total) if total else 0.0
    return result, round(rate, 4)


def _sentence_ok(sentence: str, allowed: set[str]) -> bool:
    for token in _NUMBER_RE.findall(sentence):
        if _norm(token) not in allowed:
            return False
    return True


def _split_sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.。])\s+", text.strip())
    return [p for p in parts if p]


def _norm(value: object) -> str:
    s = str(value).replace(",", "")
    try:
        f = float(s)
    except ValueError:
        return s
    return str(int(f)) if f == int(f) else str(round(f, 2))
