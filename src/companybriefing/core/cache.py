"""원본 공시 응답 캐시 (ADR-008). 재현성 + 오프라인 테스트."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

_DEFAULT_ROOT = Path("cache") / "raw"


class RawCache:
    def __init__(self, root: Path | None = None) -> None:
        self.root = root or _DEFAULT_ROOT

    def _path(self, source: str, key: str) -> Path:
        safe = key.replace("/", "_").replace("\\", "_")
        return self.root / source / f"{safe}.json"

    def load(self, source: str, key: str) -> dict[str, Any] | None:
        path = self._path(source, key)
        if not path.exists():
            return None
        data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
        return data

    def store(self, source: str, key: str, data: dict[str, Any]) -> None:
        path = self._path(source, key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
