"""어댑터 등록 (플러그인 배선). 새 국가 추가 시 여기에 register 한 줄만 더한다."""

from __future__ import annotations

from companybriefing.adapters import registry
from companybriefing.adapters.jp_edinet import EdinetAdapter
from companybriefing.adapters.kr_dart import DartAdapter
from companybriefing.adapters.tw_mops import MopsAdapter
from companybriefing.adapters.us_sec import SecAdapter

_DONE = False


def register_all() -> None:
    global _DONE
    if _DONE:
        return
    registry.register("KR", DartAdapter)
    registry.register("US", SecAdapter)
    registry.register("JP", EdinetAdapter)
    registry.register("TW", MopsAdapter)
    # CN(중국)은 추후 소스 추가 예정 — 미등록(CountryUnsupportedError 유도)
    _DONE = True
