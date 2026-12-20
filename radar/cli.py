"""Command-line entry point.

  python -m radar daily [--date YYYY-MM-DD] [--lookback N] [--only id,id]
  python -m radar report [--date YYYY-MM-DD] [--no-record]
  python -m radar backtest [--days 7]         # search previous N days and build a test report
  python -m radar verify-portals              # probe every configured portal/source
  python -m radar scheduler                   # long-running Europe/London scheduler
  python -m radar due                         # run whatever is due now (for cron / CI)
  python -m radar catchup                     # retry today's failed authorities
  python -m radar rescore                     # re-apply screen/scoring after config edits
  python -m radar status
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
from datetime import date, datetime
from logging.handlers import RotatingFileHandler

from .config import load_settings


def setup_logging(settings):
    logs = settings.path("logs_dir")
    logs.mkdir(parents=True, exist_ok=True)
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    sh = logging.StreamHandler(sys.stderr)
    sh.setFormatter(fmt)
    fh = RotatingFileHandler(logs / "radar.log", maxBytes=5_000_000, backupCount=5)
    fh.setFormatter(fmt)
    eh = RotatingFileHandler(logs / "errors.log", maxBytes=2_000_000, backupCount=5)
    eh.setLevel(logging.WARNING)
    eh.setFormatter(fmt)
    root.handlers = [sh, fh, eh]


def main(argv=None):
    p = argparse.ArgumentParser(prog="radar")
    sub = p.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("daily")
    d.add_argument("--date")
    d.add_argument("--lookback", type=int)
    d.add_argument("--only")
    d.add_argument("--no-docs", action="store_true")
    r = sub.add_parser("report")
    r.add_argument("--date")
    r.add_argument("--no-record", action="store_true")
    b = sub.add_parser("backtest")
    b.add_argument("--days", type=int, default=7)
    b.add_argument("--only")
    cu = sub.add_parser("catchup", help="retry authorities with no successful search today")
    cu.add_argument("--lookback", type=int)
    sub.add_parser("verify-portals")
    sub.add_parser("scheduler")
    sub.add_parser("due")
    sub.add_parser("status")
    sub.add_parser("rescore", help="re-apply screening & scoring to the stored register after config changes")
    a = p.parse_args(argv)

    settings = load_settings()
    setup_logging(settings)
    log = logging.getLogger("radar")
    only = a.only.split(",") if getattr(a, "only", None) else None

    if a.cmd == "daily":
        from .pipeline import run_daily
        s = run_daily(settings, date.fromisoformat(a.date) if a.date else None, a.lookback, only,
                      review_docs=not a.no_docs)
        print(json.dumps(s, indent=2))
    elif a.cmd == "report":
        from .report import ReportBuilder
        d = date.fromisoformat(a.date) if a.date else datetime.now(settings.tz).date()
        md, xl, rows = ReportBuilder(settings, d).run(record=not a.no_record)
        print(f"Report written: {md}\nExcel written:  {xl}\nApplications: {len(rows)}")
    elif a.cmd == "backtest":
        from .pipeline import run_daily
        from .report import ReportBuilder
        today = datetime.now(settings.tz).date()
        s = run_daily(settings, today, a.days + 1, only, kind="backtest")  # report window + today
        print(json.dumps(s, indent=2))
        md, xl, rows = ReportBuilder(settings, today).run(record=False)
        print(f"Backtest report: {md}\nExcel: {xl}\nApplications in report: {len(rows)}")
    elif a.cmd == "catchup":
        from .pipeline import run_daily, unresolved_today
        pending = unresolved_today(settings)
        print(f"Unresolved today: {', '.join(pending) or 'none'}")
        if pending:
            print(json.dumps(run_daily(settings, None, a.lookback, pending, kind="catchup"), indent=2))
    elif a.cmd == "verify-portals":
        from .verify import verify
        print(json.dumps(verify(settings), indent=2))
    elif a.cmd == "scheduler":
        from .scheduler import loop
        loop(settings)
    elif a.cmd == "due":
        from .scheduler import run_due
        run_due(settings)
    elif a.cmd == "rescore":
        from .rescore import rescore
        print(json.dumps(rescore(settings), indent=2))
    elif a.cmd == "status":
        from .db import DB
        db = DB(settings.path("database"))
        n = db.con.execute("SELECT count(*), max(last_checked) FROM applications").fetchone()
        runs = db.con.execute("SELECT run_id, found, new, authorities_ok, authorities_failed FROM runs "
                              "ORDER BY started DESC LIMIT 5").fetchall()
        print(f"Applications in register: {n[0]} (last checked {n[1]})")
        for r in runs:
            print(dict(r))
    log.info("Command %s complete", a.cmd)


if __name__ == "__main__":
    main()
