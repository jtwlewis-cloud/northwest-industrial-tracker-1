"""PlanIt aggregator adapter (https://www.planit.org.uk).

SECONDARY SOURCE. PlanIt scrapes council portals and exposes a free public
JSON API. It is used where no official adapter exists for an authority, or
where the official portal search failed. Every record retains the link to the
official council record, and coverage reporting states that the aggregator was
used rather than the council portal.
"""
from __future__ import annotations

import json
import logging
import re
import time
from datetime import date

from ..config import Authority
from ..dates import parse_date
from ..http import FetchError
from ..models import Application
from .base import Adapter, SourceResult

log = logging.getLogger("radar.planit")
API = "https://www.planit.org.uk/api"


def _norm(s: str) -> str:
    return re.sub(r"[^a-z]", "", s.lower().replace("&", "and"))


class PlanItAdapter(Adapter):
    name = "planit"
    official = False
    _areas: dict[str, str] | None = None

    def _area_map(self) -> dict[str, str]:
        """Area list is cached on disk for 7 days – PlanIt enforces per-client rate limits."""
        if PlanItAdapter._areas is None:
            cache = self.settings.path("database").parent / "planit_areas.json"
            if cache.exists() and time.time() - cache.stat().st_mtime < 7 * 86400:
                PlanItAdapter._areas = json.loads(cache.read_text())
                return PlanItAdapter._areas
            data = self.http.get(f"{API}/areas/json", params={"pg_sz": 1000, "select": "area_name"}).json()
            recs = data.get("records", data if isinstance(data, list) else [])
            if "error" in data:
                raise FetchError(f"PlanIt error: {data['error']}")
            PlanItAdapter._areas = {_norm(r["area_name"]): r["area_name"] for r in recs if r.get("area_name")}
            cache.parent.mkdir(parents=True, exist_ok=True)
            cache.write_text(json.dumps(PlanItAdapter._areas))
        return PlanItAdapter._areas

    def _resolve(self, auth: Authority) -> str | None:
        areas = self._area_map()
        for cand in (auth.planit_area, auth.name, auth.id.replace("_", " ")):
            if cand and _norm(cand) in areas:
                return areas[_norm(cand)]
        target = _norm(auth.planit_area or auth.name)
        hits = [v for k, v in areas.items() if k.startswith(target) or target.startswith(k)]
        return hits[0] if len(hits) == 1 else None

    rate_limited = False   # circuit breaker: once PlanIt refuses, stop calling it for the rest of the run

    def search(self, auth: Authority, start: date, end: date, screen) -> SourceResult:
        res = SourceResult(auth.id, self.name, ok=False, official=False)
        if PlanItAdapter.rate_limited:
            res.error = "Deferred – PlanIt rate limit reached earlier in this run; will retry at next catch-up"
            return res
        try:
            area = self._resolve(auth)
        except (FetchError, ValueError) as e:
            res.error = f"PlanIt area list unavailable: {e}"
            return res
        if not area:
            res.error = f"PlanIt has no area matching '{auth.planit_area or auth.name}'"
            return res
        page, total, records = 1, None, []
        while True:
            time.sleep(self.settings["http"].get("planit_delay_seconds", 4))
            try:
                data = self.http.get(f"{API}/applics/json", params={
                    "auth": area, "start_date": start.isoformat(), "end_date": end.isoformat(),
                    "pg_sz": 500, "page": page}).json()
            except (FetchError, ValueError) as e:
                if getattr(e, "status", None) == 429:
                    PlanItAdapter.rate_limited = True
                    res.error = "PlanIt rate limit (HTTP 429) – deferred to catch-up run"
                else:
                    res.error = f"PlanIt query failed: {e}"
                return res
            if "error" in data:
                res.error = f"PlanIt error: {data['error']}"
                return res
            if data.get("total") is None and not data.get("records"):
                res.error = ("PlanIt returned no data for this area (aggregator scraper may be stale) – "
                             "treated as a coverage gap, not as zero applications")
                return res
            recs = data.get("records", [])
            records += recs
            total = data.get("total", len(records))
            if not recs or len(records) >= (total or 0) or page >= self.settings["http"]["max_result_pages"]:
                break
            page += 1
        res.scanned = len(records)
        for r in records:
            of = {k: (None if v in ("See source", "") else v) for k, v in (r.get("other_fields") or {}).items()}
            ref = r.get("uid") or (r.get("name") or "").split("/")[-1]
            if not ref:
                continue
            app = Application(
                authority_id=auth.id, authority_name=auth.name, reference=ref,
                description=r.get("description") or "", address=r.get("address") or "",
                postcode=r.get("postcode"),
                received_date=parse_date(of.get("date_received")),
                validated_date=parse_date(of.get("date_validated") or r.get("start_date")),
                status=of.get("status") or r.get("app_state"),
                decision=of.get("decision"),
                application_type=of.get("application_type") or r.get("app_type"),
                applicant=of.get("applicant_name") or of.get("applicant_company"),
                agent=" – ".join(x for x in (of.get("agent_company"), of.get("agent_name")) if x) or None,
                case_officer=of.get("case_officer"), ward=of.get("ward_name"),
                url=r.get("url") or r.get("link"), documents_url=of.get("docs_url"),
                source=self.name, source_is_official=False, region=auth.region,
                sub_region=auth.sub_region, raw={"planit": {k: r.get(k) for k in
                                                           ("name", "url", "app_size", "app_type", "app_state")}},
            )
            if screen(app.description, app.address):
                res.applications.append(app)
        res.ok = True
        res.notes.append(f"Aggregator area '{area}'")
        return res
