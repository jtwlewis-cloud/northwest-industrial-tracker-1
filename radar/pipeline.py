"""Daily search pipeline: search → screen → enrich → review documents → score → store → alert."""
from __future__ import annotations

import logging
from datetime import date, datetime, timedelta

from .alerts import dispatch
from .classify import Classifier
from .config import Settings
from .db import DB
from .documents import review
from .http import Http
from .models import Application
from .scoring import score
from .sources import get_adapter
from .sources.pins import search_nsip

log = logging.getLogger("radar.pipeline")

ENRICH_MIN_PRELIM = 35   # fetch detail tabs for anything at/above this preliminary score


def unresolved_today(settings: Settings) -> list[str]:
    """Authorities with no successful search today (for catch-up runs)."""
    db = DB(settings.path("database"))
    day = datetime.now(settings.tz).date().isoformat()
    ok = {r[0] for r in db.con.execute(
        "SELECT c.authority_id FROM authority_checks c JOIN runs r USING(run_id) "
        "WHERE substr(r.started,1,10)=? AND c.ok=1", (day,))}
    return [a.id for a in settings.authorities if a.id not in ok]


def run_daily(settings: Settings, end: date | None = None, lookback: int | None = None,
              only: list[str] | None = None, kind: str = "daily", review_docs: bool = True) -> dict:
    cfg = settings.raw
    tz = settings.tz
    today = datetime.now(tz).date()
    end = end or today
    lookback = lookback or cfg["schedule"]["search_lookback_days"]
    start = end - timedelta(days=lookback - 1)
    run_id = datetime.now(tz).strftime("%Y%m%dT%H%M%S") + f"-{kind}"
    started = datetime.now(tz).isoformat(timespec="seconds")
    db = DB(settings.path("database"))
    http = Http(cfg["http"])
    clf = Classifier(cfg)
    adapters = {}

    found: dict[str, tuple[Application, object]] = {}
    ok_auths, failed_auths = [], []

    auths = [a for a in settings.authorities if not only or a.id in only]
    # core markets first, so scarce aggregator calls go where they matter most
    auths.sort(key=lambda a: (a.is_adjacent, not a.core_market))
    from .sources.planit import PlanItAdapter
    PlanItAdapter.rate_limited = False
    for auth in auths:
        success = False
        for src in auth.sources:
            adapter = adapters.setdefault(src, get_adapter(src, http, settings))
            log.info("Searching %s via %s (%s → %s)", auth.name, src, start, end)
            try:
                res = adapter.search(auth, start, end, clf.screen)
            except Exception as e:  # never let one portal kill the run
                log.exception("Unhandled error searching %s via %s", auth.id, src)
                from .sources.base import SourceResult
                res = SourceResult(auth.id, src, ok=False, error=f"Unhandled: {type(e).__name__}: {e}")
            db.log_check(run_id, auth.id, src, res.official, res.ok, res.scanned,
                         len(res.applications), res.error)
            if not res.ok:
                log.warning("FAILED %s via %s: %s", auth.id, src, res.error)
                continue
            success = True
            for app in res.applications:
                found.setdefault(app.key, (app, adapter))
            break
        (ok_auths if success else failed_auths).append(auth.id)

    # National NSIP register
    if (not only or "pins_nsip" in only) and any(n.get("enabled") and n["id"] == "pins_nsip" for n in settings.national_sources):
        res = search_nsip(http, clf.screen)
        db.log_check(run_id, "pins_nsip", "pins", True, res.ok, res.scanned, len(res.applications), res.error)
        for app in res.applications:
            found.setdefault(app.key, (app, None))
        (ok_auths if res.ok else failed_auths).append("pins_nsip")

    # Statutory press notices (Public Notice Portal) – catches advertised majors where portals are blocked
    if (not only or "press_notices" in only) and any(n.get("enabled") and n["id"] == "press_notices" for n in settings.national_sources):
        from .sources.press_notices import search_press_notices
        try:
            res = search_press_notices(http, settings, start, end, clf.screen)
        except Exception as e:
            log.exception("Press notice search failed")
            from .sources.base import SourceResult
            res = SourceResult("press_notices", "press", ok=False, official=False, error=f"Unhandled: {e}")
        db.log_check(run_id, "press_notices", "press", False, res.ok, res.scanned, len(res.applications), res.error)
        for note in res.notes[:20]:
            log.info("press: %s", note)
        for app in res.applications:
            found.setdefault(app.key, (app, None))
        (ok_auths if res.ok else failed_auths).append("press_notices")

    counts = {"new": 0, "changed": 0, "unchanged": 0}
    new_records = []
    for key, (app, adapter) in found.items():
        auth = next((a for a in settings.authorities if a.id == app.authority_id), None)
        core = bool(auth and auth.core_market)
        clf.categorise(app)
        clf.extract(app, app.description, "description")
        prelim = score(app, cfg, core)
        stored = db.get(app.authority_id, app.reference)
        needs_detail = prelim.total >= ENRICH_MIN_PRELIM and (stored is None or not stored.get("applicant"))
        if adapter is not None and auth is not None and needs_detail:
            try:
                adapter.enrich(auth, app)
                clf.categorise(app)
                clf.extract(app, app.description, "description")
            except Exception as e:
                app.extraction_notes.append(f"Enrichment failed: {e}")
        sc = score(app, cfg, core)
        reviewed = False
        already_reviewed = bool(stored and stored.get("documents_reviewed"))
        if review_docs and sc.total >= cfg["documents"]["review_min_score"] and app.document_links \
                and not already_reviewed:
            n = review(app, http, clf, cfg, settings.path("documents_cache"))
            reviewed = n > 0
            app.extraction_notes.append(f"{n} document(s) reviewed")
            sc = score(app, cfg, core)
        outcome = db.upsert(app, sc, today, cfg["schedule"]["report_window_days"], reviewed)
        counts[outcome] += 1
        if outcome == "new":
            new_records.append(db.get(app.authority_id, app.reference))

    alerts = dispatch(db, new_records, cfg, settings.path("alerts_file"))
    summary = dict(run_id=run_id, kind=kind, started=started,
                   finished=datetime.now(tz).isoformat(timespec="seconds"),
                   window_start=start.isoformat(), window_end=end.isoformat(),
                   found=len(found), new=counts["new"], changed=counts["changed"],
                   authorities_ok=len(ok_auths), authorities_failed=len(failed_auths),
                   notes=f"failed: {', '.join(failed_auths)}" if failed_auths else "")
    db.log_run(**summary)
    summary["alerts"] = alerts
    summary["failed_authorities"] = failed_auths
    summary["requests"] = http.requests_made
    log.info("Run complete: %s", summary)
    return summary
