"""Probe every configured source and record reachability (data/portal_health.json)."""
from __future__ import annotations

import json
from datetime import datetime

from .http import FetchError, Http
from .sources.planit import PlanItAdapter


def verify(settings) -> dict:
    http = Http({**settings["http"], "max_retries": 1, "delay_between_requests": 0.5})
    out = {"checked_at": datetime.now(settings.tz).isoformat(timespec="seconds"), "authorities": {}}
    planit = PlanItAdapter(http, settings)
    for a in settings.authorities:
        rec = {"name": a.name, "portal_system": a.portal_system}
        if a.portal_url:
            probe = a.portal_url.rstrip("/") + ("/search.do?action=advanced" if a.portal_system == "idox" else "")
            try:
                r = http.get(probe)
                rec["portal"] = {"ok": True, "status": r.status_code,
                                 "looks_like_idox": "online-applications" in r.text or "searchCriteria" in r.text}
            except FetchError as e:
                rec["portal"] = {"ok": False, "error": str(e)[:200]}
        if "planit" in a.sources:
            try:
                rec["planit_area"] = planit._resolve(a) or "NOT FOUND"
            except (FetchError, ValueError) as e:
                rec["planit_area"] = f"ERROR: {e}"
        out["authorities"][a.id] = rec
    path = settings.path("portal_health")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, indent=2))
    return out
