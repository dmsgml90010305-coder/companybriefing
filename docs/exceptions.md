# 예외 처리 전략

## 예외 계층 (`core/errors.py`)

| 예외 | error_code | 발생 지점 | 처리 |
|---|---|---|---|
| `PipelineError` | — | 최상위 base | 공통 error_code 보유 |
| `ResolutionError` | `E_RESOLVE` | 회사 식별 실패 | failed |
| `CountryUnsupportedError` | `E_COUNTRY` | 미지원 국가(중국 등) | failed, 안내 |
| `SourceUnavailableError` | `E_SOURCE` | 공시 API 장애 | 재시도 후 failed |
| `RateLimitError` | `E_RATE` | 429 | 백오프 재시도 |
| `ParseError` | `E_PARSE` | 파싱 실패 | 필드 단위면 fail-soft |
| `SchemaViolationError` | `E_SCHEMA` | Pydantic 검증 실패 | fail-hard |
| `ValidationError` | `E_VALIDATE` | 무결성 위반 | fail-hard, report 첨부 |

## 전략

- **네트워크 / 429**: `tenacity` 지수 백오프 재시도(최대 N회). 초과 시 `SourceUnavailableError`.
- **부분 실패(fail-soft)**: 개별 필드 파싱 실패 → 로그 + `Sourced(disclosed=False)` 대체, 파이프라인 지속.
- **무결성 위반(fail-hard)**: 연결/별도 혼용, 충돌 미해결, 스키마 위반 → `ValidationError` → 보고서 생성 중단.
- **미지원 국가**: 중국 → `CountryUnsupportedError`로 명확 반환(플러그인 미구현 안내).
- **결과 표준화**: `PipelineResult{status, profile?, json?, html?, errors[]}`. 예외를 삼키지 않고 error_code로 분류.
- **관측성**: 각 단계 구조화 로깅(`core/logging.py`), raw 응답 캐시로 사후 재현.

## 상태 판정
| status | 조건 |
|---|---|
| `ok` | 모든 hard 규칙 통과, warning 유무 무관 |
| `partial` | hard 통과했으나 핵심 섹션(재무/시총 등) 미공시 다수 |
| `failed` | hard-fail 예외 발생 (보고서 미생성) |
