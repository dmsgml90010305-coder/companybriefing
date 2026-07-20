# 모듈 간 인터페이스

모든 모듈은 아래 Protocol/시그니처를 계약(contract)으로 삼는다. 구현 교체·플러그인 확장 시 시그니처를 유지한다.

```python
# adapters/base.py
class SourceAdapter(Protocol):
    country: str
    source_type: SourceType
    def resolve(self, company_name: str) -> Identity | None: ...
    def fetch_disclosures(self, identity: Identity, *, offline: bool = False) -> RawBundle: ...

# adapters/registry.py
def register(country: str, factory: Callable[[], SourceAdapter]) -> None: ...
def get(country: str) -> SourceAdapter: ...   # 미등록 → CountryUnsupportedError

# resolver/resolver.py
class Resolver(Protocol):
    def identify(self, company_name: str) -> Identity: ...   # 국가 판별 포함, 실패 시 ResolutionError

# parser/base.py
class Parser(Protocol):
    def parse(self, raw: RawBundle, identity: Identity) -> CompanyProfile: ...

# validator/validator.py
class Validator:
    def validate(self, profile: CompanyProfile) -> CompanyProfile: ...
    #   규칙 적용 → 정규화된 profile + ValidationReport. hard-fail 시 ValidationError

# report/narrator.py
class Narrator(Protocol):
    def narrate(self, profile: CompanyProfile) -> Narration: ...   # 섹션별 문장 + inference_rate

# report/renderer.py
def render(profile: CompanyProfile, narration: Narration) -> RenderResult: ...  # (json, html)

# pipeline.py
def run(company_name: str, *, offline: bool = False) -> PipelineResult: ...
```

## RawBundle
```
RawBundle = {
  documents: list[RawDocument]   # 원본 공시 (source_type, doc_id, payload)
  fetched_at: datetime
}
```

## PipelineResult
```
PipelineResult = {
  status: "ok" | "partial" | "failed"
  profile: CompanyProfile | None
  json: dict | None
  html: str | None
  errors: list[ErrorInfo]        # error_code + message
}
```
