"""국가별 공시 소스 어댑터 (플러그인). registry에 등록되어 파이프라인에서 선택된다."""

from companybriefing.adapters import bootstrap

bootstrap.register_all()
