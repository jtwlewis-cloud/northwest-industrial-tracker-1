"""Europe/London scheduler.

Two ways to run:
  * `python -m radar scheduler` – long-running loop on an always-on host.
  * `python -m radar due`       – idempotent; run from cron / GitHub Actions
                                  hourly. Performs the daily search if it has
                                  not yet run today after 06:00 London time and
                                  the report if today is Mon/Thu after 07:00.
Both use the Europe/London zone, so BST/GMT changes are handled automatically.
"""
from __future__ import annotations

import logging
import time
from datetime import datetime

from .config import Settings
from .db import DB

log = logging.getLogger("radar.scheduler")


def _hm(s: str) -> tuple[int, int]:
    h, m = s.split(":")
    return int(h), int(m)


def daily_done(db: DB, day: str) -> bool:
    return db.con.execute("SELECT 1 FROM runs WHERE kind='daily' AND substr(started,1,10)=? AND found IS NOT NULL",
                          (day,)).fetchone() is not None


def report_done(db: DB, day: str) -> bool:
    return db.con.execute("SELECT 1 FROM report_log WHERE report_date=? LIMIT 1", (day,)).fetchone() is not None \
        or (db.con.execute("SELECT 1 FROM runs WHERE kind='report' AND substr(started,1,10)=?", (day,)).fetchone()
            is not None)


def run_due(settings: Settings, now: datetime | None = None) -> list[str]:
    from .pipeline import run_daily
    from .report import ReportBuilder

    now = now or datetime.now(settings.tz)
    day = now.date().isoformat()
    db = DB(settings.path("database"))
    done = []
    h, m = _hm(settings["schedule"]["daily_search"])
    if (now.hour, now.minute) >= (h, m) and not daily_done(db, day):
        log.info("Daily search due (%s)", now)
        run_daily(settings)
        done.append("daily")
    for slot in settings["schedule"]["reports"]:
        rh, rm = _hm(slot["time"])
        if now.strftime("%A") == slot["day"] and (now.hour, now.minute) >= (rh, rm) and not report_done(db, day):
            if not daily_done(db, day):
                log.warning("Report due but today's daily search has not completed – running it first")
                run_daily(settings)
            md, xl, rows = ReportBuilder(settings, now.date()).run(record=True)
            db.log_run(run_id=now.strftime("%Y%m%dT%H%M%S") + "-report", kind="report",
                       started=now.isoformat(timespec="seconds"), finished=datetime.now(settings.tz).isoformat(
                           timespec="seconds"), found=len(rows), notes=str(md))
            log.info("Report produced: %s", md)
            done.append("report")
    # Catch-up: retry authorities that failed today (portal outage or aggregator rate limit)
    if not done and daily_done(db, day) and now.hour < settings["schedule"].get("catchup_until_hour", 22):
        from .pipeline import unresolved_today
        last = db.con.execute("SELECT max(started) FROM runs WHERE substr(started,1,10)=? AND kind IN "
                              "('daily','catchup')", (day,)).fetchone()[0]
        gap_ok = not last or (now - datetime.fromisoformat(last)).total_seconds() >= \
            settings["schedule"].get("catchup_interval_minutes", 60) * 60
        pending = unresolved_today(settings)
        if pending and gap_ok:
            log.info("Catch-up run for %d authorities: %s", len(pending), ", ".join(pending))
            run_daily(settings, only=pending, kind="catchup")
            done.append("catchup")
    if not done:
        log.info("Nothing due at %s", now.isoformat(timespec="minutes"))
    return done


def loop(settings: Settings, poll_seconds: int = 300):
    log.info("Scheduler started (timezone %s)", settings.tz)
    while True:
        try:
            run_due(settings)
        except Exception:
            log.exception("Scheduled job failed")
        time.sleep(poll_seconds)
