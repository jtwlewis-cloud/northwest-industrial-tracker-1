"""Unit tests using synthetic fixtures only (no network)."""
from datetime import date, datetime
from pathlib import Path

import pytest

from radar.classify import Classifier
from radar.config import load_settings
from radar.db import DB
from radar.models import Application
from radar.report import FLAG_NEW, FLAG_PREV, FLAG_UPD, ReportBuilder
from radar.scheduler import run_due
from radar.scoring import score
from radar.sources.idox import parse_results

FIX = Path(__file__).parent / "fixtures"


@pytest.fixture
def settings(tmp_path):
    s = load_settings()
    for k in ("database", "reports_dir", "logs_dir", "documents_cache", "portal_health", "alerts_file"):
        s.raw["paths"][k] = str(tmp_path / k)
    s.raw["paths"]["database"] = str(tmp_path / "radar.sqlite")
    s.raw["paths"]["alerts_file"] = str(tmp_path / "alerts.md")
    return s


@pytest.fixture
def clf(settings):
    return Classifier(settings.raw)


def test_register_loads_all_nw_authorities(settings):
    ids = {a.id for a in settings.authorities}
    gm = {"manchester", "trafford", "salford", "bolton", "bury", "oldham", "rochdale", "stockport", "tameside", "wigan"}
    mers = {"liverpool", "knowsley", "sefton", "st_helens", "wirral"}
    assert gm <= ids and mers <= ids
    assert {"warrington", "halton", "blackburn", "blackpool", "cumberland", "westmorland_furness"} <= ids
    assert all(a.region == "adjacent" for a in settings.authorities if a.sub_region == "Deeside & North Wales")


def test_idox_results_parse():
    rows, nxt = parse_results((FIX / "idox_results.html").read_text(), "https://example.gov.uk/online-applications")
    assert len(rows) == 2
    assert rows[0]["reference"] == "TEST/0001/FUL"
    assert rows[0]["validated"] == "Wed 09 Dec 2026"
    assert "keyVal=TEST001" in rows[0]["url"]
    assert nxt and "page=2" in nxt


def test_screen(clf):
    assert clf.screen("Erection of a warehouse (Use Class B8) with offices")
    assert clf.screen("Construction of a data centre campus with substation")
    assert not clf.screen("Single storey rear extension to dwelling")
    assert not clf.screen("Advertisement consent for illuminated signage")
    assert not clf.screen("Erection of 12 dwellings")
    assert not clf.screen("Change of use of vacant commercial building (Class E) to a hand car wash facility")
    assert not clf.screen("Outline application for 74 apartments with 2 ground floor commercial units")
    assert clf.screen("Discharge of conditions attached to permission for employment development (B2, B8)")


def test_screen_uses_address_and_detects_truncation(clf):
    assert clf.screen("Prior notification for demolition of existing redundant buildings",
                      "BMI Group Manufacturing UK Ltd The Brickworks Cale Lane Aspull Wigan")
    assert not clf.screen("Single storey rear extension to dwelling", "Unit 4 Test Industrial Estate")
    assert clf.truncated("Outline planning application for mixed use development up...")
    assert clf.screen("Outline planning application for up to 350 dwellings, up to 2,500 sqm employment/commercial "
                      "uses (Use Classes E(g)(ii) and E(g)(iii))")


def test_regressions_from_live_backtest(settings, clf):
    # false positives seen 18 Dec 2026
    assert not clf.screen("Permission in Principle for the erection of up to 1 dwelling on Land to the West of Mill Hey Farm",
                          "Land To West Of Mill Hey Farm Back Lane Longton Preston")
    assert not clf.screen("Installation of modular air source heat pump for a temporary period of 18 months, removal of "
                          "existing unit and associated new and replacement pipework, and minor works to the New Warehouse")
    # residential-led outline with ancillary employment: captured, but not Priority 1/2
    app = Application("bury", "72821", description="Outline planning application for mixed use development for up to "
                      "350 dwellings (Use Class C3), up to 2,500 sqm employment/commercial uses (Use Classes E(g)(ii) "
                      "and E(g)(iii))", applicant="X Ltd", validated_date="2026-12-15")
    assert clf.screen(app.description)
    clf.categorise(app)
    clf.extract(app, app.description, "description")
    assert score(app, settings.raw).total < 60
    # NSIP rail-freight logistics park lifts to at least Priority 2
    n = Application("pins_nsip", "TR0510001", description="Intermodal Logistics Park North", source="pins",
                    applicant="ILPN Ltd", application_type="Nationally Significant Infrastructure Project (DCO)")
    clf.categorise(n)
    assert score(n, settings.raw, True).total >= 60


def test_extraction_and_conversion(clf):
    app = Application("trafford", "X/1", description="Erection of a warehouse (Use Class B8) totalling "
                      "23,500 sq m GIA, 18m to eaves, 32 dock levellers, on a 12.5 ha site. Demolition of existing 4,000 sq m building")
    clf.categorise(app)
    clf.extract(app, app.description, "description")
    assert app.proposed_sqft == round(23500 * 10.7639)
    assert app.existing_sqft == round(4000 * 10.7639)
    assert app.site_acres == pytest.approx(12.5 * 2.47105, 0.01)
    assert app.eaves_m == 18
    assert "B8" in app.use_classes
    assert "32 dock levellers" in app.loading


def test_scoring_priority(settings, clf):
    app = Application("warrington", "W/1", description="Outline application for up to 1,200,000 sq ft of B8 "
                      "logistics floorspace at Omega, Warrington", applicant="Test Developments Ltd",
                      validated_date="2026-12-10", region="north_west")
    clf.categorise(app)
    clf.extract(app, app.description, "description")
    sc = score(app, settings.raw, core_market=True)
    assert sc.total >= 80 and sc.band.startswith("Priority 1")
    small = Application("bury", "B/1", description="Discharge of condition 3 (materials) for industrial unit")
    clf.categorise(small)
    assert score(small, settings.raw).total < 40


def test_db_dedupe_and_change_tracking(settings, clf):
    db = DB(settings.path("database"))
    app = Application("trafford", "T/1", description="Erection of B8 warehouse 10,000 sq m", status="Pending",
                      validated_date="2026-12-10")
    clf.categorise(app)
    sc = score(app, settings.raw)
    assert db.upsert(app, sc, date(2026, 12, 11)) == "new"
    assert db.upsert(app, sc, date(2026, 12, 12)) == "unchanged"
    app.status = "Approved"
    assert db.upsert(app, sc, date(2026, 12, 13)) == "changed"
    assert db.con.execute("select count(*) from applications").fetchone()[0] == 1
    assert db.changes_since("2026-12-01")[0]["field"] == "status"


def test_late_discovery(settings, clf):
    db = DB(settings.path("database"))
    app = Application("bolton", "L/1", description="B2 factory", validated_date="2026-11-01")
    clf.categorise(app)
    db.upsert(app, score(app, settings.raw), date(2026, 12, 14))
    assert db.get("bolton", "L/1")["late_discovery"] == 1


def test_report_flags_across_overlapping_reports(settings, clf):
    db = DB(settings.path("database"))
    app = Application("trafford", "R/1", authority_name="Trafford Council", description="Erection of B8 warehouse 20,000 sq m",
                      validated_date="2026-12-10", url="https://example/1")
    clf.categorise(app)
    clf.extract(app, app.description, "description")
    db.upsert(app, score(app, settings.raw), date(2026, 12, 11))
    md, xl, rows = ReportBuilder(settings, date(2026, 12, 14)).run()          # Monday
    assert rows[0]["flag"] == FLAG_NEW and md.exists() and xl.exists()
    _, _, rows = ReportBuilder(settings, date(2026, 12, 17)).run()             # Thursday overlap
    assert rows[0]["flag"] == FLAG_PREV
    app.status = "Approved"
    db.upsert(app, score(app, settings.raw), date(2026, 12, 18))
    _, _, rows = ReportBuilder(settings, date(2026, 12, 21)).run()
    assert rows[0]["flag"] == FLAG_UPD
    text = md.read_text()
    for sec in ("1. Executive summary", "2. Priority opportunities", "6. Data centre developments",
                "9. Updates to previously identified", "11. Search coverage and limitations"):
        assert sec in text


def test_scheduler_runs_only_when_due(settings, monkeypatch):
    calls, clock = [], {}

    def fake_run(s, *a, **k):
        calls.append(k.get("kind", "daily"))
        DB(s.path("database")).log_run(run_id=f"r{len(calls)}", kind=k.get("kind", "daily"),
                                       started=clock["now"].isoformat(), found=0)
    monkeypatch.setattr("radar.pipeline.run_daily", fake_run)
    real_run_due = run_due

    def run_due_at(s, now):
        clock["now"] = now
        return real_run_due(s, now)
    tz = settings.tz
    assert run_due_at(settings, datetime(2026, 12, 14, 5, 30, tzinfo=tz)) == []
    # Monday 07:05 London: daily + report due
    monkeypatch.setattr("radar.scheduler.daily_done", lambda db, d: bool(calls))
    assert run_due_at(settings, datetime(2026, 12, 14, 7, 5, tzinfo=tz)) == ["daily", "report"]
    # 09:00: authorities with no successful search today are retried (catch-up) ...
    assert run_due_at(settings, datetime(2026, 12, 14, 9, 0, tzinfo=tz)) == ["catchup"]
    # ... but not again within the catch-up interval
    assert run_due_at(settings, datetime(2026, 12, 14, 9, 20, tzinfo=tz)) == []


def test_press_notice_split_and_attribution(settings):
    from radar.sources.press_notices import council_matcher, split_applications
    body = ("TEST BOROUGH COUNCIL NOTICE OF PROPOSED DEVELOPMENTS Reason for notice: Major Planning Application "
            "Application No: 2026/0001/FULM Application Type: Full Planning (Major) Location: Unit 1, Test Park, WA8 0XX "
            "Proposal: Erection of a B8 warehouse of 12,000 sq m Applicant: Test Ltd "
            "Reason for notice: Conservation Area Application No: 2026/0002/FUL Application Type: Full Planning "
            "Location: 1 High Street Proposal: Replacement windows Applicant: A Person")
    apps = split_applications(body)
    assert [a["application no"] for a in apps] == ["2026/0001/FULM", "2026/0002/FUL"]
    assert apps[0]["applicant"] == "Test Ltd" and "B8 warehouse" in apps[0]["proposal"]
    m = council_matcher(settings.authorities)
    hit = lambda t: next((a.id for a, p in m if p.search(t)), None)  # noqa: E731
    assert hit("WARRINGTON BOROUGH COUNCIL NOTICE OF PROPOSED DEVELOPMENTS") == "warrington"
    assert hit("Cheshire East Council gives notice") == "cheshire_east"
    assert hit("Lancashire County Council") == "lancashire_cc"
    assert hit("Lancaster City Council") == "lancaster"
    assert hit("Land at Manchester Road, Warrington") is None
