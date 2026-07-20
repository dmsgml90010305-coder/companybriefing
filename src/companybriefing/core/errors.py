"""예외 계층 — docs/exceptions.md 참조.

원칙: 예외를 삼키지 않고 error_code로 분류한다. 파이프라인 최상위에서
PipelineError를 잡아 PipelineResult(status="failed", errors=[...])로 변환한다.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from companybriefing.models.company import ValidationReport


class PipelineError(Exception):
    """파이프라인 최상위 예외. 모든 하위 예외는 error_code를 갖는다."""

    error_code: str = "E_PIPELINE"

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class ResolutionError(PipelineError):
    """회사명으로 기업/국가를 식별하지 못함."""

    error_code = "E_RESOLVE"


class CountryUnsupportedError(PipelineError):
    """지원하지 않는 국가 (예: 중국 — 플러그인 미구현)."""

    error_code = "E_COUNTRY"


class SourceUnavailableError(PipelineError):
    """공식 공시 소스 접근 실패 (네트워크/장애)."""

    error_code = "E_SOURCE"


class RateLimitError(SourceUnavailableError):
    """공시 API rate limit (429). 백오프 재시도 대상."""

    error_code = "E_RATE"


class ParseError(PipelineError):
    """원본 공시 파싱 실패."""

    error_code = "E_PARSE"


class SchemaViolationError(PipelineError):
    """표준 JSON 스키마(Pydantic) 검증 실패."""

    error_code = "E_SCHEMA"


class ValidationError(PipelineError):
    """무결성 규칙 위반 (연결/별도 혼용, 충돌 미해결 등). 보고서 생성 차단."""

    error_code = "E_VALIDATE"

    def __init__(self, message: str, report: ValidationReport | None = None) -> None:
        super().__init__(message)
        self.report = report
