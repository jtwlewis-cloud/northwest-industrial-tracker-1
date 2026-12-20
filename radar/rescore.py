"""Re-apply screening and scoring to every stored application (after config/scoring changes).

Records that no longer pass the screen are retained (history is never deleted) but are
moved to band 'Screened out (rescore)' so they drop out of reports.
"""
from __future__ import annotations

import json
from dataclasses import fields

from .classify import Classifier
from .db import DB, LIST_FIELDS
from .models import Application
from .scoring import score

SCREENED_OUT = "Screened out (rescore)"


def rescore(settings) -> dict:
    db = DB(settings.path("database"))
    clf = Classifier(settings.raw)
    names = {f.name for f in fields(Application)}
    out = {"rescored": 0, "screened_out": 0, "band_changes": []}
    for rec in db.all():
        app = Application(**{k: v for k, v in rec.items() if k in names and k not in ("raw",)})
        app.categories, app.use_classes = [], []
        auth = next((a for a in settings.authorities if a.id == app.authority_id), None)
        keep = app.source == "pins" or clf.screen(app.description, app.address)
        clf.categorise(app)
        sc = score(app, settings.raw, bool(auth and auth.core_market))
        band = sc.band if keep else SCREENED_OUT
        if band != rec["band"]:
            out["band_changes"].append(f"{app.authority_id} {app.reference}: {rec['band']} → {band} ({sc.total})")
        db.con.execute(
            "UPDATE applications SET categories=?, use_classes=?, score=?, score_fee=?, score_scale=?, "
            "score_relevance=?, score_early=?, score_evidence=?, band=?, rationale=?, opportunities=?, "
            "recommended_action=? WHERE authority_id=? AND reference=?",
            (json.dumps(app.categories), json.dumps(app.use_classes), sc.total if keep else 0, sc.fee, sc.scale,
             sc.relevance, sc.early, sc.evidence, band, json.dumps(sc.rationale), json.dumps(sc.opportunities),
             sc.action if keep else "Screened out after rule change – retained for audit only",
             app.authority_id, app.reference))
        out["rescored"] += 1
        out["screened_out"] += 0 if keep else 1
    db.con.commit()
    return out
