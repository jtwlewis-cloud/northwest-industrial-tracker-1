# North West Industrial, Logistics & Data Centre Planning Radar

Automated planning-intelligence workflow for the Cushman & Wakefield North West Logistics & Industrial team.
It searches the region's planning registers every day, keeps a persistent master register, scores each
relevant application for commercial opportunity, and produces the Monday and Thursday report
**“Cushman & Wakefield – North West Industrial & Logistics – Planning Intelligence”** in Markdown and Excel.

## What it does

| Stage | Module | Notes |
|---|---|---|
| Authority register | `config/authorities.yaml` | 41 LPAs (GM, Merseyside, Cheshire, Warrington, Halton, Lancashire, Blackburn, Blackpool, Cumbria) + Deeside/North Wales (reported separately) + PINS NSIP register |
| Search | `radar/sources/` | `idox` (official Idox Public Access), `agile` (official Welsh API), `planit` (aggregator fallback), `pins` (NSIP), `press_notices` (statutory newspaper notices) |
| Screening & extraction | `radar/classify.py` | keyword/regex screen on description **and** address; sq m → sq ft (10.7639), ha → acres, eaves, MW, docks, use class, candidate occupier |
| Document review | `radar/documents.py` | for score ≥ 60: downloads planning statement, D&A, application form, TA, etc. and extracts facts with the source document cited |
| Scoring | `radar/scoring.py` | Fee 30 · Scale 25 · Relevance 20 · Early engagement 15 · Evidence 10; P1 ≥ 80, P2 ≥ 60, P3 ≥ 40 |
| Register | `radar/db.py` → `data/radar.sqlite` | PK = authority + reference; duplicate prevention; change log; report log; site grouping; coverage audit; alert log |
| Reports | `radar/report.py` | Sections 1–11, Deeside/N Wales/NSIP section, full ranked schedule, flags NEW / LATE DISCOVERY / UPDATED / PREVIOUSLY REPORTED; Excel with schedule, master register, changes, coverage audit |
| Alerts | `radar/alerts.py` | score ≥ 85 or any new data centre → `reports/alerts.md`, optional Teams/Slack webhook and SMTP email |
| Scheduling | `radar/scheduler.py`, `.github/workflows/`, `deploy/` | Europe/London: daily search 06:00, report Mon & Thu 07:00 |

All thresholds, keywords, locations, weights and authorities are in `config/` — no code changes needed.

## Commands

```bash
pip install -r requirements.txt
python -m radar verify-portals          # probe every portal / aggregator area → data/portal_health.json
python -m radar backtest --days 7       # search previous 7 days and write a test report (not logged as issued)
python -m radar daily                   # daily search (10-day rolling window catches late validation)
python -m radar report [--date YYYY-MM-DD]
python -m radar due                     # idempotent: runs whatever is due now in Europe/London time
python -m radar scheduler               # long-running loop for an always-on host
python -m radar status
python -m pytest -q
```

## Data integrity rules built in

* Received/validated dates come from the portal; reporting periods use them, never discovery date alone.
* An application first found more than 7 days after validation is flagged **LATE DISCOVERY**.
* Every report logs what it contained, so overlapping Monday/Thursday reports mark items **PREVIOUSLY REPORTED** and
  only re-surface them as **UPDATED** when a material field (status, decision, description, applicant, agent,
  occupier, floorspace, site area, power) changes.
* Applicant, agent, developer, occupier and landowner are separate fields and never inferred from each other.
  Occupiers found by text pattern are marked “candidate – verify”. Missing values are “Not disclosed”.
* A failed portal is logged with the error and shown in section 11; it is never reported as searched.
  A successful search that lists zero applications is flagged as a possible gap.
* Aggregator-sourced records are labelled as such; links always point to the council record.

## Coverage position (verified 18 Dec 2026 from the cloud environment)

| Route | Authorities (backtest 11–18 Dec 2026) |
|---|---|
| Official Idox portal searched directly | Bury, Oldham, Stockport, Tameside, Wigan, Knowsley, Halton, Chorley & South Ribble (shared), West Lancashire; plus PINS NSIP register |
| Official portal blocks cloud/datacentre IPs (Idox firewall IDX002, resets or 403) | Trafford, Bolton, Sefton, St Helens, Cheshire West, Blackpool, Wyre, Lancaster, Liverpool, Cheshire East, Warrington, Wirral, Flintshire (Agile API). Knowsley and Halton are intermittent |
| Migrated to Arcus (Salesforce) register – no direct adapter yet | Manchester, Salford, Rochdale, Burnley |
| Covered via PlanIt aggregator | Manchester, Trafford*, Salford, Bolton, Rochdale, Cheshire West, Sefton*, St Helens*, Fylde*, Wyre*, Lancaster, Burnley, Pendle, Hyndburn, Lancashire CC (*low volume – likely crawl lag) |
| PlanIt has **no data** (confirmed twice) | Liverpool, Wirral, Cheshire East, Warrington, Blackburn, Blackpool, Preston, Ribble Valley, Rossendale |
| Not yet searched – PlanIt rate limit (hourly catch-up retries) | Cumberland, Westmorland & Furness, Lake District NPA, Flintshire, Wrexham, Denbighshire, Conwy, Anglesey |

**Statutory press notices (added 21 Dec 2026).** Every run also reads new planning notices from the Public Notice
Portal (News Media Association), using the site's published sitemap, and keeps North West / North Wales postcodes.
Councils must advertise major applications (≥1,000 sq m or ≥1 ha) and EIA, listed-building and conservation-area
applications, so this catches the larger schemes in councils whose portals block cloud servers. In a three-week test it
attributed notices to 24 councils, including Warrington, Liverpool, Wirral, Preston, Blackburn, Blackpool, Rossendale,
Cumberland, Westmorland & Furness and Wrexham. Limits: minor applications are not advertised; notices appear typically one
to three weeks after validation; no notices were found for Cheshire East in the test window, so it remains a gap.

PlanIt allows roughly 10 queries before refusing for about an hour, so the scheduler searches core markets first,
stops at the first refusal and retries the remainder hourly until 22:00.

**Implication:** the biggest coverage lever is *where* the radar runs. Run from a UK fixed-IP machine (C&W office
network / VM, or a desktop) and most blocked Idox portals are expected to become directly searchable; this must be
confirmed with `verify-portals` on that machine. Next adapters to build, in commercial priority order: the Idox
`index.html?fa=` platform (Warrington, Cheshire East, Wirral, Liverpool) and Arcus (Manchester, Salford, Rochdale, Burnley).

## Deployment options

1. **UK office machine / VM (recommended):** `deploy/crontab.example` (uses `CRON_TZ=Europe/London`), or Windows
   Task Scheduler running `python -m radar due` hourly between 06:00 and 08:00.
2. **GitHub Actions:** `.github/workflows/planning-radar.yml` fires 05:05/06:05/07:05 UTC and `radar due` decides in
   London time; the database and reports are committed back. Scheduled workflows only run from the default branch,
   and GitHub's runners are cloud IPs, so expect the same portal blocks as above.
3. **Claude scheduled task (active):** a fresh cloud session each morning at 05:53 Europe/London runs
   `scripts/scheduled_run.sh` (daily search → catch-up → Mon/Thu report at 07:00 → commit/push), then reviews new
   Priority 1/2 and data centre applications, completes the follow-up research checklist and sends a push notification.
   The register persists in git on the radar branch. Coverage is the same as the cloud backtest (see above).

Alert channels are configured by environment variables / repository secrets: `RADAR_ALERT_WEBHOOK`,
`RADAR_SMTP_HOST`, `RADAR_SMTP_PORT`, `RADAR_SMTP_USER`, `RADAR_SMTP_PASS`, `RADAR_SMTP_FROM`, `RADAR_SMTP_TO`.
