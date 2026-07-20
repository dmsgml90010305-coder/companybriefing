"""CLI 진입점. 기본은 fixture/cache 를 건너뛰고 바로 온라인 공시 API 를 조회한다.

    python -m companybriefing "삼성전자"
    python -m companybriefing "TSMC" --out out/ --offline
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from companybriefing.pipeline import run


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="companybriefing", description="기업개요 보고서 자동 생성"
    )
    parser.add_argument("company", help="회사명 (예: 삼성전자, TSMC, KLA)")
    parser.add_argument("--out", default="out", help="출력 디렉토리 (기본 out/)")
    parser.add_argument(
        "--offline", action="store_true", help="fixtures/cache 만 사용 (네트워크 호출 없음)"
    )
    parser.add_argument(
        "--use-fixtures",
        action="store_true",
        help="fixture/cache 우선 사용 후 online 폴백 (테스트/데모용, 기본값 아님)",
    )
    args = parser.parse_args(argv)

    force_online = not args.offline and not args.use_fixtures
    result = run(args.company, offline=args.offline, force_online=force_online)

    if result.status == "failed":
        for err in result.errors:
            print(f"[{err.error_code}] {err.message}", file=sys.stderr)
        return 1

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    slug = (result.profile.identity.ticker if result.profile else None) or args.company
    slug = slug.replace("/", "_")

    (out_dir / f"{slug}.json").write_text(
        json.dumps(result.json, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (out_dir / f"{slug}.html").write_text(result.html or "", encoding="utf-8")

    print(f"status={result.status}  →  {out_dir / (slug + '.json')} , {out_dir / (slug + '.html')}")
    if result.profile:
        print(f"Claude 추론률: {result.profile.validation.inference_rate * 100:.2f}%")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
