"""Source adapter interface."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Callable

from ..config import Authority
from ..http import Http
from ..models import Application


@dataclass
class SourceResult:
    authority_id: str
    source: str
    ok: bool
    applications: list[Application] = field(default_factory=list)
    scanned: int = 0                 # total applications listed by the portal in window
    error: str | None = None
    official: bool = True
    notes: list[str] = field(default_factory=list)


class Adapter:
    name = "base"
    official = True

    def __init__(self, http: Http, settings):
        self.http = http
        self.settings = settings

    def search(self, auth: Authority, start: date, end: date,
               screen: Callable[[str], bool]) -> SourceResult:  # pragma: no cover
        raise NotImplementedError

    def enrich(self, auth: Authority, app: Application) -> None:
        """Fetch detail fields (applicant, agent, documents). Optional."""
        return None


def get_adapter(name: str, http: Http, settings) -> Adapter:
    from .agile import AgileAdapter
    from .idox import IdoxAdapter
    from .planit import PlanItAdapter
    return {"idox": IdoxAdapter, "agile": AgileAdapter, "planit": PlanItAdapter}[name](http, settings)
