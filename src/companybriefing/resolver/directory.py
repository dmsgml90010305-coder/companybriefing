"""회사 디렉토리 — 이름/별칭 → Identity(국가 + 등록식별자).

결정론적 오프라인 식별원. 여기 없는 기업은 resolver 가 온라인 검색으로 폴백한다.
registry_id 는 각 소스의 조회 키:
  KR=종목코드, US=CIK(zero-padded 10), JP=EDINET code(E#####), TW=종목코드
"""

from __future__ import annotations

from companybriefing.models.company import Identity


def _kr(name: str, ticker: str, en: str) -> Identity:
    return Identity(
        name=name, name_local=name, name_en=en, country="KR",
        ticker=ticker, exchange="KRX", registry_id=ticker, industry="반도체",
    )


def _us(name: str, ticker: str, cik: str) -> Identity:
    return Identity(
        name=name, name_en=name, country="US", ticker=ticker,
        exchange="NASDAQ", registry_id=cik.zfill(10), industry="Semiconductor Equipment",
    )


def _jp(name: str, ticker: str, edinet: str, en: str) -> Identity:
    # registry_id=ticker (fixture 키/캐시 키). 온라인은 ticker→edinet_code 를 /search 로 해석.
    return Identity(
        name=name, name_local=name, name_en=en, country="JP", ticker=ticker,
        exchange="TSE", registry_id=ticker, industry="半導体製造装置",
    )


def _tw(name: str, ticker: str, en: str) -> Identity:
    return Identity(
        name=name, name_en=en, country="TW", ticker=ticker,
        exchange="TWSE", registry_id=ticker, industry="Semiconductor",
    )


_COMPANIES: list[Identity] = [
    # 한국
    _kr("삼성전자", "005930", "Samsung Electronics"),
    _kr("SK하이닉스", "000660", "SK hynix"),
    _kr("드림텍", "192650", "Dreamtech"),
    # 미국
    _us("KLA", "KLAC", "0000319201"),
    _us("Lam Research", "LRCX", "0000707549"),
    _us("Applied Materials", "AMAT", "0000006951"),
    _us("Teradyne", "TER", "0000097210"),
    # 일본
    _jp("DISCO", "6146", "E01738", "DISCO Corporation"),
    _jp("Advantest", "6857", "E01836", "Advantest"),
    _jp("Tokyo Electron", "8035", "E01608", "Tokyo Electron"),
    # 대만
    _tw("TSMC", "2330", "Taiwan Semiconductor"),
    _tw("ASE", "3711", "ASE Technology"),
    _tw("SPIL", "2325", "Siliconware Precision"),
]

# 별칭 → 정규 이름
_ALIASES: dict[str, str] = {
    "samsung": "삼성전자",
    "samsung electronics": "삼성전자",
    "삼성": "삼성전자",
    "sk hynix": "SK하이닉스",
    "하이닉스": "SK하이닉스",
    "dreamtech": "드림텍",
    "klac": "KLA",
    "kla-tencor": "KLA",
    "lam": "Lam Research",
    "lrcx": "Lam Research",
    "amat": "Applied Materials",
    "applied": "Applied Materials",
    "ter": "Teradyne",
    "advantest": "Advantest",
    "tokyo electron": "Tokyo Electron",
    "tel": "Tokyo Electron",
    "disco": "DISCO",
    "tsmc": "TSMC",
    "台積電": "TSMC",
    "台积电": "TSMC",
    "ase": "ASE",
    "spil": "SPIL",
}


def _normalize(name: str) -> str:
    return name.strip().lower()


_BY_NAME: dict[str, Identity] = {}
for _ident in _COMPANIES:
    _BY_NAME[_normalize(_ident.name)] = _ident
    if _ident.name_en:
        _BY_NAME[_normalize(_ident.name_en)] = _ident
    if _ident.ticker:
        _BY_NAME[_normalize(_ident.ticker)] = _ident


def lookup(name: str) -> Identity | None:
    key = _normalize(name)
    if key in _ALIASES:
        key = _normalize(_ALIASES[key])
    ident = _BY_NAME.get(key)
    return ident.model_copy(deep=True) if ident is not None else None


def all_companies() -> list[Identity]:
    return [c.model_copy(deep=True) for c in _COMPANIES]
