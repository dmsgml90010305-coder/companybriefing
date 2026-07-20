"""fixture/cache-first 어댑터 기반 클래스. 국가 어댑터는 _fetch_online 만 구현한다."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from companybriefing.adapters.base import load_fixture_bundle
from companybriefing.core.cache import RawCache
from companybriefing.core.errors import SourceUnavailableError
from companybriefing.core.logging import get_logger
from companybriefing.models.company import Identity
from companybriefing.models.enums import SourceType
from companybriefing.models.raw import RawBundle, RawDocument
from companybriefing.resolver.directory import lookup

log = get_logger(__name__)


class FixtureFirstAdapter:
    """공통 fetch 흐름: fixture → cache → online. 재현성/오프라인 보장 (ADR-008)."""

    country: str
    source_type: SourceType

    def resolve(self, company_name: str) -> Identity | None:
        ident = lookup(company_name)
        if ident is not None and ident.country == self.country:
            return ident
        return None

    def fetch_disclosures(
        self, identity: Identity, *, offline: bool = False, force_online: bool = False
    ) -> RawBundle:
        rid = identity.registry_id or identity.ticker or identity.name

        # force_online: fixture/cache 를 건너뛰고 실제 공시 API 로 직행(실연동 검증용).
        if not force_online:
            bundle = load_fixture_bundle(self.country, rid)
            if bundle is not None:
                log.info("fixture 사용: %s/%s", self.country, rid)
                return bundle

            cache = RawCache()
            cached = cache.load(self.source_type.value, rid)
            if cached is not None:
                log.info("cache 사용: %s/%s", self.source_type.value, rid)
                return _bundle_from_cache(cached)

            if offline:
                raise SourceUnavailableError(
                    f"오프라인 모드인데 fixture/cache 가 없습니다: {self.country}/{rid}"
                )

        log.info("online 조회: %s/%s", self.source_type.value, rid)
        docs = self._fetch_online(identity)
        bundle = RawBundle(documents=docs, fetched_at=datetime.now(UTC))
        RawCache().store(self.source_type.value, rid, _cache_from_bundle(bundle))
        return bundle

    def _fetch_online(self, identity: Identity) -> list[RawDocument]:  # pragma: no cover
        raise NotImplementedError


def _cache_from_bundle(bundle: RawBundle) -> dict[str, Any]:
    return bundle.model_dump(mode="json")


def _bundle_from_cache(data: dict[str, Any]) -> RawBundle:
    return RawBundle.model_validate(data)
