# companybriefing

반도체 기업의 **공식 공시(DART / SEC EDGAR / EDINET / MOPS)** 만을 근거로
기업 개요 보고서를 100% 자동 생성하는 E2E 시스템.

## 원칙

- **LLM(Claude)은 보고서 문장 작성만 담당**한다. 데이터 생성·추정·추론은 하지 않는다.
- 모든 수치·사실은 공시에서 파싱 → 표준 JSON 정규화 → 검증(Validator) 후에만 보고서에 들어간다.
- 값이 없으면 `미공시`로 출력한다.

## 파이프라인

```
회사명 → 식별 → 국가 판별 → 공시 API 검색 → 파싱 → 표준 JSON → 검증 → 보고서(JSON+HTML)
```

## 지원 국가

| 국가 | 소스 | 상태 |
|---|---|---|
| 한국 | DART (OpenDART REST) | **실연동** (설립·대표·연결 4개년 손익) |
| 미국 | SEC EDGAR (XBRL companyfacts) | **실연동** (연결 4개년 손익·발행주식수) |
| 일본 | EDINET DB (edinetdb.jp) | **실연동** (연결 4개년 손익·설립·대표) |
| 대만 | MOPS (신 JSON API t164sb04) | **실연동** (연결 우선·별도 폴백, 최근 4개년 손익) |
| 중국 | (추후) | 플러그인 자리만 |

> 영업이익은 공시에 항목이 있을 때만 채우고, 없으면(예: 일부 SEC 파일러) `미공시`로 남긴다(추정 금지).
>
> 시가총액: 공시 항목이 아니므로 **naver(한국) > yahoo(전 시장) 인용** 순으로 값을 그대로 가져온다(소스 표기).
> 발행주식수×종가 직접계산은 하지 않는다(액면분할·증자 시 오차). 현재는 naver(한국)/yahoo(전 시장)에서 인용.

## 설치 / 실행

```bash
pip install -e ".[dev]"

# 환경변수 (실연동 시)
export DART_API_KEY=...          # OpenDART
export SEC_USER_AGENT="you@example.com"
export EDINETDB_API_KEY=...      # edinetdb.jp (일본)
export ANTHROPIC_API_KEY=...     # 보고서 서술 생성 (없으면 템플릿 문장 사용)

# 실행 (기본 = 실연동, fixture/cache 건너뛰고 실제 공시 API 직행)
export DART_API_KEY=...
python -m companybriefing "삼성전자"
export SEC_USER_AGENT="회사명 you@example.com"          # SEC 정책: 연락처 포함 UA 선언
python -m companybriefing "KLA" --out out/

# 오프라인(픽스처/캐시)만 사용 — 네트워크 없이 실행
python -m companybriefing "삼성전자" --offline

# fixture/cache 우선 사용 후 online 폴백 (테스트/데모용)
python -m companybriefing "삼성전자" --use-fixtures
```

## 개발

```bash
mypy src/
ruff check src/ tests/
pytest -q
python -m companybriefing.schema_gen   # docs/schema/company_profile.schema.json 재생성
```

설계 문서는 `docs/` (ADR / ERD / interfaces / exceptions) 참고.
