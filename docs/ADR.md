# ADR — Architecture Decision Records

## ADR-001 — 계층형 파이프라인 + 국가별 플러그인 어댑터
- **결정**: `Resolver → Adapter(국가별) → Parser → Validator → Reporter` 5단 파이프라인. 국가별 소스는 공통 `SourceAdapter` 프로토콜을 구현하는 플러그인으로 분리.
- **이유**: 지원 국가 확장(중국 등)이 요구사항. 어댑터를 레지스트리에 등록만 하면 파이프라인 코드 변경 없이 확장 가능.
- **결과**: `adapters/base.py` Protocol을 만족하는 클래스를 `adapters/registry.py`에 country code로 등록.

## ADR-002 — LLM은 결정론적 데이터 경로에서 완전 분리
- **결정**: 데이터 수집·계산·검증은 순수 파이썬(결정론적). LLM은 검증 통과된 JSON을 입력받아 서술 문장만 생성.
- **이유**: 목표 "정확도 99%+, Claude 추론률 1% 이하". LLM이 수치 근처에 못 오게 구조적 차단.
- **결과**: `report/narrator.py`. 생성 문장은 post-check(숫자/고유명사가 원본 JSON에 존재하는지 대조)로 검증, 불일치 문장 폐기.

## ADR-003 — 모든 값은 출처(Provenance)를 동반 (`Sourced[T]`)
- **결정**: 스칼라 값을 `{ value, source_id, as_of, basis, disclosed, computed }`로 감싸는 제네릭 `Sourced` 래퍼.
- **이유**: 데이터 충돌 우선순위, 소스 표기, 기준일 명시를 데이터 모델 수준에서 강제.
- **결과**: 미공시는 `disclosed=false, value=null`. 보고서에서 자동 `미공시` 렌더.

## ADR-004 — 연결 우선 · 혼용 금지를 Validator가 강제
- **결정**: 재무/직원수/제품비중은 연결(consolidated) 기준으로 일관, 별도(separate)와 혼용 금지.
- **결과**: `validator/rules/consolidation.py`. 위반 시 hard-fail.

## ADR-005 — 데이터 충돌은 소스 우선순위로 단일 값 채택 (혼합 금지)
- **결정**: `DART > SEC > EDINET > AnnualReport > IR > ESG > 기타` 순위로 최상위 소스 1개만 채택. 평균·병합 금지.
- **결과**: `validator/rules/conflict.py` + `SOURCE_PRIORITY`.

## ADR-006 — 단위·통화 정규화 레이어
- **결정**: 내부는 원자 단위(raw amount + currency), 출력 시 억원/억달러/억엔 변환. 결정론적 함수, LLM 미개입.
- **결과**: `core/units.py`.

## ADR-007 — Fail-soft(데이터) vs Fail-hard(무결성) 이원화
- **결정**: 개별 필드 누락 → `미공시` 부분 성공(fail-soft). 스키마 위반·혼용·충돌 미해결 → 보고서 차단(fail-hard).
- **결과**: `ValidationReport`의 `issues`를 severity error/warning로 분리.

## ADR-008 — 캐시 & 재현성
- **결정**: 원본 공시 응답(raw)을 `cache/raw/<source>/<id>.json`에 저장. 재실행 시 동일 입력→동일 출력.
- **결과**: `core/cache.py`. 테스트는 픽스처/캐시로 네트워크 없이 실행.
