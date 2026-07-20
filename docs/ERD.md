# ERD — 데이터 모델

문서형(Document) 집합체. `CompanyProfile`이 aggregate root이며 모든 하위 값은 임베드된다.

```
CompanyProfile (aggregate root)
 ├─1─ Identity            회사명 / 티커 / 거래소 / 국가 / 등록식별자 / 산업
 ├─1─ Establishment       설립일                         ── Sourced[date]
 ├─1─ Representative      대표(이름/직위)                 ── Sourced[str]   (추론 금지)
 ├─N─ Ownership.Shareholder  주주명, 지분율               ── each Sourced
 ├─1─ MarketCap           시총 / 방법 / 주식수 / 주가 / 통화 ── Sourced
 ├─N─ Business.Segment    제품·부문명, 매출, 비중, basis   ── each Sourced
 ├─1─ Employees           직원수, basis, 기준일           ── Sourced[int]
 ├─N─ Financials.FiscalYear  연도, 매출, 영업이익,
 │                          영업이익률(계산), 순이익        ── each Sourced
 └─1─ Metadata
        ├─N─ SourceRef    source_id, source_type, url, retrieved_at
        └─1─ ValidationReport  passed, issues[], consolidation_basis, inference_rate
```

## 관계 규칙
- 모든 leaf 값은 `Sourced[T]`로 `SourceRef.source_id`를 참조한다 (provenance).
- `FiscalYear`는 최근 **4개년**, 전부 `consolidated` basis로 일관한다.
- `Segment.revenue_pct < 1%` → `기타(Others)`로 집계한다.
- `Employees`는 basis(연결 총원 > 연결 종속 합산 > 별도)와 기준일을 반드시 동반한다.

## 카디널리티
| 관계 | 카디널리티 |
|---|---|
| CompanyProfile ─ Shareholder | 1 : N |
| CompanyProfile ─ Segment | 1 : N |
| CompanyProfile ─ FiscalYear | 1 : N (=4) |
| CompanyProfile ─ SourceRef | 1 : N |
| Sourced ─ SourceRef | N : 1 (source_id 참조) |
