"""CompanyProfile Pydantic 모델에서 JSON Schema를 생성한다.

    python -m companybriefing.schema_gen
"""

from __future__ import annotations

import json
from pathlib import Path

from companybriefing.models.company import CompanyProfile

_OUT = Path("docs") / "schema" / "company_profile.schema.json"


def generate() -> Path:
    schema = CompanyProfile.model_json_schema()
    _OUT.parent.mkdir(parents=True, exist_ok=True)
    _OUT.write_text(json.dumps(schema, ensure_ascii=False, indent=2), encoding="utf-8")
    return _OUT


if __name__ == "__main__":
    path = generate()
    print(f"wrote {path}")
