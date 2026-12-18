"""Persistent SQLite master register.

Primary key: (authority_id, reference). Re-finding an application updates
`last_checked`; changes to material fields are written to `changes` and flag
the record as updated for the next report.
"""
from __future__ import annotations

import json
import re
import sqlite3
from datetime import date, datetime
from pathlib import Path
from typing import Any, Iterable

from .models import Application

MATERIAL_FIELDS = ["status", "decision", "description", "application_type", "applicant", "agent",
                   "occupier", "proposed_sqft", "site_acres", "power_mw"]

SCHEMA = """
CREATE TABLE IF NOT EXISTS applications (
  authority_id TEXT NOT NULL,
  reference TEXT NOT NULL,
  authority_name TEXT, region TEXT, sub_region TEXT,
  description TEXT, address TEXT, postcode TEXT,
  received_date TEXT, validated_date TEXT,
  status TEXT, decision TEXT, application_type TEXT,
  applicant TEXT, agent TEXT, developer TEXT, occupier TEXT, landowner TEXT, architect TEXT,
  case_officer TEXT, ward TEXT,
  url TEXT, documents_url TEXT, source TEXT, source_is_official INTEGER,
  categories TEXT, use_classes TEXT,
  proposed_sqft REAL, existing_sqft REAL, floorspace_basis TEXT, site_acres REAL,
  eaves_m REAL, power_mw REAL, loading TEXT, programme TEXT,
  extraction_notes TEXT, document_links TEXT,
  score INTEGER, score_fee INTEGER, score_scale INTEGER, score_relevance INTEGER,
  score_early INTEGER, score_evidence INTEGER, band TEXT, rationale TEXT,
  opportunities TEXT, recommended_action TEXT,
  site_group TEXT,
  first_identified TEXT NOT NULL, last_checked TEXT NOT NULL, last_changed TEXT,
  late_discovery INTEGER DEFAULT 0,
  documents_reviewed INTEGER DEFAULT 0,
  analyst_notes TEXT,
  PRIMARY KEY (authority_id, reference)
);
CREATE TABLE IF NOT EXISTS changes (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  authority_id TEXT, reference TEXT, detected_at TEXT, field TEXT, old_value TEXT, new_value TEXT,
  reported INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS report_log (
  report_id TEXT, report_date TEXT, authority_id TEXT, reference TEXT, flag TEXT,
  PRIMARY KEY (report_id, authority_id, reference)
);
CREATE TABLE IF NOT EXISTS runs (
  run_id TEXT PRIMARY KEY, kind TEXT, started TEXT, finished TEXT,
  window_start TEXT, window_end TEXT, found INTEGER, new INTEGER, changed INTEGER,
  authorities_ok INTEGER, authorities_failed INTEGER, notes TEXT
);
CREATE TABLE IF NOT EXISTS authority_checks (
  run_id TEXT, authority_id TEXT, source TEXT, official INTEGER, ok INTEGER,
  scanned INTEGER, matched INTEGER, error TEXT, checked_at TEXT,
  PRIMARY KEY (run_id, authority_id, source)
);
CREATE TABLE IF NOT EXISTS alerts (
  authority_id TEXT, reference TEXT, raised_at TEXT, reason TEXT, channels TEXT,
  PRIMARY KEY (authority_id, reference)
);
CREATE INDEX IF NOT EXISTS ix_app_first ON applications(first_identified);
CREATE INDEX IF NOT EXISTS ix_app_group ON applications(site_group);
"""

LIST_FIELDS = {"categories", "use_classes", "extraction_notes", "document_links", "rationale", "opportunities"}


def site_group_key(app: Application) -> str:
    """Key used to link related applications on the same site."""
    pc = app.postcode or ""
    if not pc:
        m = re.search(r"\b([A-Z]{1,2}\d[A-Z\d]?\s*\d[A-Z]{2})\b", (app.address or "").upper())
        pc = m.group(1) if m else ""
    if pc:
        return f"{app.authority_id}:{pc.replace(' ', '').upper()}"
    words = re.findall(r"[a-z0-9]+", (app.address or "").lower())
    words = [w for w in words if w not in {"land", "at", "the", "of", "and", "site", "former", "to", "rear", "unit", "units"}]
    return f"{app.authority_id}:" + "-".join(words[:5])


class DB:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.con = sqlite3.connect(path)
        self.con.row_factory = sqlite3.Row
        self.con.executescript(SCHEMA)

    # -------------------------------------------------------------- helpers
    @staticmethod
    def _enc(k, v):
        if k in LIST_FIELDS:
            return json.dumps(v or [], ensure_ascii=False)
        if isinstance(v, bool):
            return int(v)
        return v

    @staticmethod
    def decode(row: sqlite3.Row) -> dict[str, Any]:
        d = dict(row)
        for k in LIST_FIELDS:
            if k in d and d[k]:
                try:
                    d[k] = json.loads(d[k])
                except ValueError:
                    pass
            elif k in d:
                d[k] = []
        return d

    def get(self, authority_id: str, reference: str) -> dict | None:
        r = self.con.execute("SELECT * FROM applications WHERE authority_id=? AND upper(reference)=upper(?)",
                             (authority_id, reference.strip())).fetchone()
        return self.decode(r) if r else None

    # -------------------------------------------------------------- upsert
    def upsert(self, app: Application, sc, today: date, late_days: int = 7,
               documents_reviewed: bool = False) -> str:
        """Insert or update. Returns 'new', 'changed' or 'unchanged'."""
        now = today.isoformat()
        existing = self.get(app.authority_id, app.reference)
        d = app.to_dict()
        d.pop("raw", None)
        d.update(score=sc.total, score_fee=sc.fee, score_scale=sc.scale, score_relevance=sc.relevance,
                 score_early=sc.early, score_evidence=sc.evidence, band=sc.band, rationale=sc.rationale,
                 opportunities=sc.opportunities, recommended_action=sc.action, site_group=site_group_key(app))
        if existing is None:
            best = app.best_date()
            late = bool(best and (today - date.fromisoformat(best)).days > late_days)
            d.update(first_identified=now, last_checked=now, last_changed=None, late_discovery=int(late),
                     documents_reviewed=int(documents_reviewed))
            cols = list(d)
            self.con.execute(f"INSERT INTO applications ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
                             [self._enc(k, d[k]) for k in cols])
            self.con.commit()
            return "new"
        changed = []
        for f in MATERIAL_FIELDS:
            old, new = existing.get(f), d.get(f)
            if new in (None, "", []) or str(old or "").strip() == str(new).strip():
                continue
            if isinstance(old, float) and isinstance(new, (int, float)) and abs(old - new) < 1:
                continue
            changed.append((f, old, new))
        # never let a less-complete record wipe richer stored data
        for k, v in list(d.items()):
            if v in (None, "", []) and existing.get(k) not in (None, "", []):
                d[k] = existing[k]
        d.update(first_identified=existing["first_identified"], late_discovery=existing["late_discovery"],
                 last_checked=now, last_changed=now if changed else existing.get("last_changed"),
                 documents_reviewed=int(documents_reviewed or existing.get("documents_reviewed") or 0),
                 analyst_notes=existing.get("analyst_notes"))
        cols = [c for c in d if c not in ("authority_id", "reference")]
        self.con.execute(f"UPDATE applications SET {','.join(c + '=?' for c in cols)} "
                         "WHERE authority_id=? AND upper(reference)=upper(?)",
                         [self._enc(c, d[c]) for c in cols] + [app.authority_id, app.reference.strip()])
        for f, old, new in changed:
            self.con.execute("INSERT INTO changes (authority_id, reference, detected_at, field, old_value, new_value) "
                             "VALUES (?,?,?,?,?,?)", (app.authority_id, existing["reference"], now, f,
                                                      None if old is None else str(old), str(new)))
        self.con.commit()
        return "changed" if changed else "unchanged"

    # -------------------------------------------------------------- runs/audit
    def log_run(self, **kw):
        cols = list(kw)
        self.con.execute(f"INSERT OR REPLACE INTO runs ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
                         [kw[c] for c in cols])
        self.con.commit()

    def log_check(self, run_id, authority_id, source, official, ok, scanned, matched, error):
        self.con.execute("INSERT OR REPLACE INTO authority_checks VALUES (?,?,?,?,?,?,?,?,?)",
                         (run_id, authority_id, source, int(official), int(ok), scanned, matched, error,
                          datetime.utcnow().isoformat(timespec="seconds")))
        self.con.commit()

    # -------------------------------------------------------------- queries
    def all(self, where: str = "1=1", params: Iterable = ()) -> list[dict]:
        return [self.decode(r) for r in self.con.execute(
            f"SELECT * FROM applications WHERE {where} ORDER BY score DESC, validated_date DESC", tuple(params))]

    def related(self, app: dict) -> list[dict]:
        return [r for r in self.all("site_group=?", (app["site_group"],))
                if not (r["authority_id"] == app["authority_id"] and r["reference"] == app["reference"])]

    def previously_reported(self, authority_id, reference, before_report: str) -> list[str]:
        return [r[0] for r in self.con.execute(
            "SELECT report_id FROM report_log WHERE authority_id=? AND reference=? AND report_id<>? ORDER BY report_date",
            (authority_id, reference, before_report))]

    def changes_since(self, since: str) -> list[dict]:
        return [dict(r) for r in self.con.execute(
            "SELECT * FROM changes WHERE detected_at>=? ORDER BY detected_at", (since,))]

    def log_report(self, report_id, report_date, rows: list[tuple[str, str, str]]):
        self.con.executemany("INSERT OR REPLACE INTO report_log VALUES (?,?,?,?,?)",
                             [(report_id, report_date, a, r, f) for a, r, f in rows])
        self.con.commit()

    def checks_between(self, start: str, end: str) -> list[dict]:
        return [dict(r) for r in self.con.execute(
            "SELECT c.* FROM authority_checks c JOIN runs r USING(run_id) "
            "WHERE substr(r.started,1,10) BETWEEN ? AND ? ORDER BY c.checked_at", (start, end))]

    def runs_between(self, start: str, end: str) -> list[dict]:
        return [dict(r) for r in self.con.execute(
            "SELECT * FROM runs WHERE substr(started,1,10) BETWEEN ? AND ? ORDER BY started", (start, end))]

    def alert_raised(self, authority_id, reference) -> bool:
        return self.con.execute("SELECT 1 FROM alerts WHERE authority_id=? AND reference=?",
                                (authority_id, reference)).fetchone() is not None

    def record_alert(self, authority_id, reference, reason, channels):
        self.con.execute("INSERT OR REPLACE INTO alerts VALUES (?,?,?,?,?)",
                         (authority_id, reference, datetime.utcnow().isoformat(timespec="seconds"), reason,
                          ",".join(channels)))
        self.con.commit()
