"""Report Generator — profile → (구조화 JSON, HTML). 삼성전자 기업개요 양식."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, select_autoescape

from companybriefing.models.company import CompanyProfile
from companybriefing.report.formatting import build_view
from companybriefing.report.narrator import Narrator

_TEMPLATES = Path(__file__).parent / "templates"


@dataclass
class RenderResult:
    json: dict[str, Any]
    html: str


def _env() -> Environment:
    return Environment(
        loader=FileSystemLoader(str(_TEMPLATES)),
        autoescape=select_autoescape(["html", "j2"]),
    )


def render(profile: CompanyProfile, narrator: Narrator | None = None) -> RenderResult:
    view = build_view(profile)
    narr = (narrator or Narrator()).narrate(profile, view)

    template = _env().get_template("company_overview.html.j2")
    html = template.render(
        view=view, narration=narr, inference_rate=profile.validation.inference_rate
    )
    return RenderResult(json=profile.model_dump(mode="json"), html=html)
