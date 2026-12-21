"""Monday & Thursday consolidated report – Markdown and Excel outputs."""
from __future__ import annotations

import re
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import quote_plus

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from .config import Settings
from .db import DB
from .models import ND

TITLE = "CUSHMAN & WAKEFIELD\nNORTH WEST INDUSTRIAL & LOGISTICS\nPLANNING INTELLIGENCE"

FLAG_NEW, FLAG_LATE, FLAG_UPD, FLAG_PREV = "NEW", "LATE DISCOVERY", "UPDATED", "PREVIOUSLY REPORTED"
FLAG_UNDATED = "NEW TO REGISTER (application date not disclosed)"


def nd(v, fmt=None):
    if v in (None, "", []):
        return ND
    if fmt == "sqft":
        return f"{v:,.0f}"
    if fmt == "acres":
        return f"{v:,.1f}"
    return str(v)


def _occupier_led(r):
    t = r["description"] or ""
    return bool(r.get("occupier")) or bool(re.search(
        r"extension to (the )?existing|existing (factory|warehouse|premises|unit)|relocat", t, re.I))


def _speculative(r):
    return bool(re.search(r"speculative|industrial units|trade counter|flexible (B2|B8|E\(g\))|units? .*(B2|B8)",
                          r["description"] or "", re.I))


def primary_section(r) -> str:
    cats = set(r.get("categories") or [])
    if r["band"].startswith("Priority 1"):
        return "2"
    if "Data centre" in cats:
        return "6"
    if _occupier_led(r):
        return "3"
    if _speculative(r) or cats & {"Industrial & logistics", "Cold storage"} and not cats & {"Early-stage / land"}:
        return "4"
    if "Manufacturing & production" in cats:
        return "5"
    if cats & {"Early-stage / land", "Redevelopment"}:
        return "7"
    return "8"


SECTION_TITLES = {
    "2": "2. Priority opportunities requiring immediate action",
    "3": "3. Named occupier-led developments",
    "4": "4. Speculative industrial and logistics developments",
    "5": "5. Manufacturing and production facilities",
    "6": "6. Data centre developments",
    "7": "7. Industrial land and redevelopment opportunities",
    "8": "8. Other relevant applications",
}


class ReportBuilder:
    def __init__(self, settings: Settings, report_date: date):
        self.s = settings
        self.cfg = settings.raw
        self.db = DB(settings.path("database"))
        self.d = report_date
        days = self.cfg["schedule"]["report_window_days"]
        self.start = report_date - timedelta(days=days)
        self.end = report_date - timedelta(days=1)
        self.report_id = f"{report_date.isoformat()}-{report_date.strftime('%a')}"

    # ------------------------------------------------------------ selection
    def select(self):
        s, e, d = self.start.isoformat(), self.end.isoformat(), self.d.isoformat()
        candidates = self.db.all(
            "(first_identified BETWEEN ? AND ?) OR (coalesce(validated_date, received_date) BETWEEN ? AND ?) "
            "OR (last_changed BETWEEN ? AND ?)", (s, d, s, e, s, d))
        candidates = [c for c in candidates if not (c["band"] or "").startswith("Screened out")]
        rows = []
        for r in candidates:
            prev = self.db.previously_reported(r["authority_id"], r["reference"], self.report_id)
            r["previous_reports"] = prev
            if not prev:
                if r["late_discovery"]:
                    r["flag"] = FLAG_LATE
                elif not (r.get("validated_date") or r.get("received_date")):
                    r["flag"] = FLAG_UNDATED
                else:
                    r["flag"] = FLAG_NEW
            else:
                last = prev[-1][:10]
                r["flag"] = FLAG_UPD if (r.get("last_changed") and r["last_changed"] > last) else FLAG_PREV
            r["related"] = self.db.related(r)
            rows.append(r)
        rows.sort(key=lambda r: (-(r["score"] or 0), r["flag"] != FLAG_NEW))
        return rows

    # ------------------------------------------------------------ markdown
    def _size(self, r):
        bits = []
        if r.get("proposed_sqft"):
            bits.append(f"{r['proposed_sqft']:,.0f} sq ft ({r.get('floorspace_basis') or 'basis not stated'})")
        if r.get("existing_sqft"):
            bits.append(f"existing {r['existing_sqft']:,.0f} sq ft")
        if r.get("site_acres"):
            bits.append(f"{r['site_acres']:,.1f} acres")
        return "; ".join(bits) or ND

    def _source(self, r):
        url = r.get("url")
        lab = ("official record" if r.get("source_is_official") else
               "statutory press notice (Public Notice Portal)" if r.get("source") == "press" else
               "council record (found via PlanIt aggregator)")
        return f"[{lab}]({url})" if url else ND

    def card(self, r, full=True) -> str:
        L = [f"#### {r['authority_name']} – {r['reference']}  ·  {r['score']}/100  ·  `{r['flag']}`", ""]
        L.append(f"**{r['address'] or ND}**  ")
        L.append(f"{r['description']}")
        L.append("")
        L.append("| Field | Detail |\n|---|---|")
        fields = [
            ("Status", nd(r.get("status"))), ("Application type", nd(r.get("application_type"))),
            ("Received / validated", f"{nd(r.get('received_date'))} / {nd(r.get('validated_date'))}"),
            ("First identified", r["first_identified"]),
            ("Applicant", nd(r.get("applicant"))), ("Agent / planning consultant", nd(r.get("agent"))),
            ("Developer", nd(r.get("developer"))), ("Named occupier / end user", nd(r.get("occupier"))),
            ("Landowner", nd(r.get("landowner"))), ("Architect", nd(r.get("architect"))),
            ("Floorspace / site", self._size(r)), ("Use class", nd(", ".join(r.get("use_classes") or []))),
            ("Eaves", f"{r['eaves_m']} m" if r.get("eaves_m") else ND),
            ("Loading / yard", nd(r.get("loading"))),
            ("Power", f"{r['power_mw']:g} MW" if r.get("power_mw") else ND),
            ("Programme", nd(r.get("programme"))),
            ("Score breakdown", f"Fee {r['score_fee']}/30 · Scale {r['score_scale']}/25 · Relevance "
                                f"{r['score_relevance']}/20 · Early {r['score_early']}/15 · Evidence {r['score_evidence']}/10"),
            ("Source", self._source(r)),
        ]
        if r.get("documents_url"):
            fields.append(("Documents", f"[documents tab]({r['documents_url']})"))
        for k, v in fields:
            L.append(f"| {k} | {str(v).replace('|', '/')} |")
        L.append("")
        if full:
            L.append("**Why it matters (evidence):** " + ("; ".join(r.get("rationale") or []) or ND) + ".")
            L.append("")
            L.append("**How C&W could engage (hypothesis – to be validated):** " +
                     ("; ".join(r.get("opportunities") or []) or ND) + ".")
            L.append("")
            if r["band"].startswith("Priority 1"):
                L.append(f"**Priority 1 rationale:** scored {r['score']}/100 – fee potential {r['score_fee']}/30 and "
                         f"scale {r['score_scale']}/25 drive the classification; early-engagement score "
                         f"{r['score_early']}/15 indicates the window to approach ahead of competitors.")
                L.append("")
                L.append(self.followup(r))
            notes = r.get("extraction_notes") or []
            if notes:
                L.append("<details><summary>Extraction evidence</summary>\n")
                L += [f"- {n}" for n in notes[:12]]
                L.append("\n</details>\n")
            if r.get("related"):
                L.append("**Related applications on same site:** " + ", ".join(
                    f"{x['reference']} ({nd(x.get('application_type'))}, {nd(x.get('status'))})" for x in r["related"][:6]))
                L.append("")
        L.append(f"**Recommended action:** {r['recommended_action']}")
        L.append("")
        return "\n".join(L)

    @staticmethod
    def followup(r) -> str:
        who = (r.get("applicant") or "").split(" (")[0]
        ch = f"https://find-and-update.company-information.service.gov.uk/search?q={quote_plus(who)}" if who else None
        items = [
            ("Applicant corporate background", f"[Companies House search]({ch})" if ch else "Applicant not disclosed – obtain from application form"),
            ("Existing NW portfolio / operating locations", "To research"),
            ("Recent expansion announcements", "To research"),
            ("Land ownership", "HM Land Registry title search recommended" if not r.get("landowner") else r["landowner"]),
            ("Development partners", nd(r.get("developer"))),
            ("Appointed property agents", "None identified to date (this does not mean none are appointed)"),
            ("Business contacts", "Use agent/consultant on application form as first point of contact: " + nd(r.get("agent"))),
            ("Potential property requirements", "; ".join(r.get("opportunities") or []) or ND),
        ]
        return "**Follow-up research checklist**\n\n| Item | Status / evidence |\n|---|---|\n" + "\n".join(
            f"| {a} | {b} |" for a, b in items) + "\n"

    def table(self, rows) -> str:
        h = ("| # | Flag | Score | Band | Authority | Ref | Address | Description | Type | Size | Applicant | Agent | Validated | Link |\n"
             "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
        out = [h]
        for i, r in enumerate(rows, 1):
            desc = (r["description"] or "")[:140].replace("|", "/")
            out.append(f"| {i} | {r['flag']} | {r['score']} | {r['band'].split(' - ')[0]} | {r['authority_name']} | "
                       f"{r['reference']} | {(r['address'] or '')[:70].replace('|', '/')} | {desc} | "
                       f"{nd(r.get('application_type'))} | {self._size(r)} | {nd(r.get('applicant'))[:40]} | "
                       f"{nd(r.get('agent'))[:40]} | {nd(r.get('validated_date'))} | "
                       f"{'[link](' + r['url'] + ')' if r.get('url') else ND} |")
        return "\n".join(out)

    def coverage(self):
        checks = self.db.checks_between(self.start.isoformat(), self.d.isoformat())
        runs = self.db.runs_between(self.start.isoformat(), self.d.isoformat())
        by_auth: dict[str, dict] = {}
        for c in checks:
            a = by_auth.setdefault(c["authority_id"], {"official_ok": 0, "aggregator_ok": 0, "failed": 0, "errors": set(),
                                                        "scanned": 0, "matched": 0})
            if c["ok"]:
                a["scanned"] = max(a["scanned"], c["scanned"] or 0)
                a["matched"] = max(a["matched"], c["matched"] or 0)
                a["official_ok" if c["official"] else "aggregator_ok"] += 1
            else:
                a["failed"] += 1
                if c["error"]:
                    a["errors"].add(c["error"][:140])
        return by_auth, runs

    def build_markdown(self, rows) -> str:
        reg = [r for r in rows if r["region"] == "north_west"]
        adj = [r for r in rows if r["region"] != "north_west"]
        new = [r for r in rows if r["flag"] in (FLAG_NEW, FLAG_LATE, FLAG_UNDATED)]
        p1 = [r for r in reg if r["band"].startswith("Priority 1") and r["flag"] != FLAG_PREV]
        p2 = [r for r in reg if r["band"].startswith("Priority 2") and r["flag"] != FLAG_PREV]
        by_auth, runs = self.coverage()
        all_ids = [a.id for a in self.s.authorities] + ["pins_nsip", "press_notices"]
        ok = [a for a in all_ids if a in by_auth and (by_auth[a]["official_ok"] or by_auth[a]["aggregator_ok"])]
        off = [a for a in ok if by_auth[a]["official_ok"]]
        failed = [a for a in all_ids if a in by_auth and a not in ok]
        unsearched = [a for a in all_ids if a not in by_auth]

        L = ["# " + TITLE.replace("\n", "  \n"), "",
             f"**Report date:** {self.d:%A %d %B %Y}  ",
             f"**Reporting period:** {self.start:%d %b %Y} – {self.end:%d %b %Y} (preceding seven calendar days)  ",
             f"**Report ID:** {self.report_id}  ",
             f"**Search runs in period:** {len(runs)}", ""]

        # 1. Executive summary
        L += ["## 1. Executive summary", ""]
        L.append(f"- **{len(new)}** applications newly identified this period "
                 f"({sum(r['flag'] == FLAG_LATE for r in rows)} late discoveries; "
                 f"{sum(r['flag'] == FLAG_UNDATED for r in rows)} first added to the register with no application date, e.g. NSIP projects); "
                 f"**{sum(r['flag'] == FLAG_UPD for r in rows)}** previously reported applications updated; "
                 f"**{sum(r['flag'] == FLAG_PREV for r in rows)}** previously reported and unchanged (schedule only).")
        L.append(f"- **{len(p1)}** Priority 1 and **{len(p2)}** Priority 2 opportunities in the North West; "
                 f"**{len(adj)}** applications in Deeside / North Wales / NSIP reported separately.")
        dc = [r for r in rows if "Data centre" in (r.get("categories") or [])]
        if dc:
            L.append(f"- **{len(dc)}** data centre-related applications.")
        tot_sqft = sum(r.get("proposed_sqft") or 0 for r in new)
        if tot_sqft:
            L.append(f"- Disclosed proposed floorspace across new applications: **{tot_sqft:,.0f} sq ft** "
                     f"(only where stated; many applications do not disclose floorspace in the headline).")
        L.append(f"- Coverage: **{len(ok)}/{len(all_ids)}** registers searched successfully "
                 f"({len(off)} via official portal/API, {len(ok) - len(off)} via aggregator only); "
                 f"**{len(failed)}** failed; **{len(unsearched)}** not searched. See section 11.")
        top = [r for r in reg if r["flag"] != FLAG_PREV][:3]
        if top:
            L.append("- Lead opportunities: " + "; ".join(
                f"{r['authority_name']} {r['reference']} ({r['score']}/100) – {(r['description'] or '')[:90]}…" for r in top))
        L.append("")

        # 2–8
        sections = {k: [] for k in SECTION_TITLES}
        for r in reg:
            if r["flag"] == FLAG_PREV:
                continue
            sections[primary_section(r)].append(r)
        for k, title in SECTION_TITLES.items():
            L += [f"## {title}", ""]
            items = sections[k]
            if not items:
                L += ["No new or updated applications in this category this period.", ""]
                continue
            detailed = [r for r in items if r["score"] >= 60 or k in ("2", "6")]
            brief = [r for r in items if r not in detailed]
            for r in detailed:
                L.append(self.card(r, full=True))
            if brief:
                L.append(self.table(brief))
                L.append("")

        # Adjacent
        L += ["## Deeside, North Wales and national (NSIP) – reported separately", ""]
        adj_new = [r for r in adj if r["flag"] != FLAG_PREV]
        if adj_new:
            for r in adj_new:
                if r["score"] >= 60:
                    L.append(self.card(r, full=True))
            L.append(self.table(adj_new))
        else:
            L.append("No new or updated applications.")
        L.append("")

        # 9. Updates
        L += ["## 9. Updates to previously identified applications", ""]
        changes = self.db.changes_since(self.start.isoformat())
        upd = [r for r in rows if r["flag"] == FLAG_UPD]
        if upd:
            L.append("| Authority | Ref | Field | Previous | Now | Detected |\n|---|---|---|---|---|---|")
            keys = {(r["authority_id"], r["reference"]) for r in upd}
            for c in changes:
                if (c["authority_id"], c["reference"]) in keys:
                    L.append(f"| {c['authority_id']} | {c['reference']} | {c['field']} | "
                             f"{(c['old_value'] or ND)[:80]} | {(c['new_value'] or '')[:80]} | {c['detected_at']} |")
        else:
            L.append("No material changes detected to previously reported applications.")
        L.append("")

        # 10. Actions
        L += ["## 10. Recommended actions for the agency team", ""]
        acts = [r for r in rows if r["flag"] != FLAG_PREV and r["score"] >= 60]
        if acts:
            for r in acts[:15]:
                L.append(f"- **{r['authority_name']} {r['reference']}** ({r['score']}/100): {r['recommended_action']} "
                         f"Angle: {', '.join((r.get('opportunities') or [])[:2]) or ND}.")
        else:
            L.append("- No Priority 1 or 2 opportunities this period; continue monitoring Priority 3 items.")
        if failed:
            L.append(f"- Manually check registers that could not be searched: {', '.join(failed)}.")
        L.append("")

        # 11. Coverage
        L += ["## 11. Search coverage and limitations", ""]
        L.append(f"- Registers in scope: {len(all_ids)} ({len(self.s.authorities)} LPAs + NSIP register + statutory press notices).")
        L.append(f"- Searched successfully at least once in period: {len(ok)}. Official source: {len(off)}. "
                 f"Aggregator only: {len(ok) - len(off)}.")
        L.append(f"- Applications held in this report: {len(rows)}.")
        L.append("")
        L.append("| Authority | Official OK | Aggregator OK | Failed attempts | Max apps listed / relevant (single run) | Last error / note |\n|---|---|---|---|---|---|")
        names = {a.id: a.name for a in self.s.authorities}
        names["pins_nsip"] = "Planning Inspectorate NSIP register"
        names["press_notices"] = "Statutory press notices (Public Notice Portal) – regional supplement"
        for aid in all_ids:
            a = by_auth.get(aid)
            if not a:
                L.append(f"| {names[aid]} | – | – | – | – | **Not searched in period** |")
                continue
            err = next(iter(a["errors"]), "") if a["errors"] else ""
            if (a["official_ok"] or a["aggregator_ok"]) and a["scanned"] == 0 and aid not in ("pins_nsip", "press_notices"):
                err = "⚠ Search succeeded but listed 0 applications – possible portal/aggregator gap; verify manually. " + err
            low = self.cfg["schedule"].get("aggregator_low_volume_warning", 5)
            if a["aggregator_ok"] and not a["official_ok"] and 0 < a["scanned"] < low:
                err = (f"⚠ Only {a['scanned']} applications listed via aggregator – likely crawl lag; "
                       "verify on council portal. ") + err
            L.append(f"| {names[aid]} | {a['official_ok']} | {a['aggregator_ok']} | {a['failed']} | "
                     f"{a['scanned']} / {a['matched']} | {err.replace('|', '/')} |")
        L += ["", "**Limitations**", "",
              "- Applications are screened on description text; schemes with uninformative descriptions may be missed until documents are published.",
              "- Floorspace, site area, eaves, power and occupier fields are extracted only where stated in the description or reviewed documents; otherwise shown as “Not disclosed”.",
              "- Occupier names extracted from documents are marked “candidate – verify” until confirmed.",
              "- Aggregator-sourced records (PlanIt) depend on that service's crawl timing and may lag council portals by several days.",
              "- Scores are a triage tool, not a valuation or a substitute for professional judgement.", ""]

        # Schedule
        L += ["## Appendix – Full application schedule (ranked by commercial opportunity)", "", self.table(rows), ""]
        return "\n".join(L)

    # ------------------------------------------------------------ excel
    def build_excel(self, rows, path: Path):
        wb = Workbook()
        hdr_fill = PatternFill("solid", fgColor="1F2A44")
        hdr_font = Font(color="FFFFFF", bold=True)
        cols = [("Flag", "flag"), ("Score", "score"), ("Band", "band"), ("Region", "region"),
                ("Sub-region", "sub_region"), ("Authority", "authority_name"), ("Reference", "reference"),
                ("Received", "received_date"), ("Validated", "validated_date"), ("First identified", "first_identified"),
                ("Status", "status"), ("Address", "address"), ("Postcode", "postcode"), ("Description", "description"),
                ("Application type", "application_type"), ("Applicant", "applicant"), ("Developer", "developer"),
                ("Occupier / end user", "occupier"), ("Landowner", "landowner"), ("Agent / consultant", "agent"),
                ("Architect", "architect"), ("Proposed sq ft", "proposed_sqft"), ("Floorspace basis", "floorspace_basis"),
                ("Existing sq ft", "existing_sqft"), ("Site acres", "site_acres"), ("Use class", "use_classes"),
                ("Eaves (m)", "eaves_m"), ("Loading / yard", "loading"), ("Power (MW)", "power_mw"),
                ("Programme", "programme"), ("Categories", "categories"), ("Fee /30", "score_fee"),
                ("Scale /25", "score_scale"), ("Relevance /20", "score_relevance"), ("Early /15", "score_early"),
                ("Evidence /10", "score_evidence"), ("Opportunities", "opportunities"),
                ("Recommended action", "recommended_action"), ("Official link", "url"),
                ("Documents", "documents_url"), ("Source", "source"), ("Site group", "site_group")]

        def sheet(ws, data):
            ws.append([c[0] for c in cols])
            for c in ws[1]:
                c.fill, c.font = hdr_fill, hdr_font
                c.alignment = Alignment(wrap_text=True, vertical="top")
            for r in data:
                vals = []
                for _, k in cols:
                    v = r.get(k)
                    if isinstance(v, list):
                        v = "; ".join(map(str, v))
                    vals.append(ND if v in (None, "") and k in ("applicant", "occupier", "landowner", "agent",
                                                                  "developer", "architect") else v)
                ws.append(vals)
                link_col = [k for _, k in cols].index("url") + 1
                if r.get("url"):
                    cell = ws.cell(row=ws.max_row, column=link_col)
                    cell.hyperlink = r["url"]
                    cell.font = Font(color="0563C1", underline="single")
            ws.freeze_panes = "H2"
            ws.auto_filter.ref = ws.dimensions
            widths = {"Description": 70, "Address": 40, "Opportunities": 45, "Recommended action": 45}
            for i, (name, _) in enumerate(cols, 1):
                ws.column_dimensions[get_column_letter(i)].width = widths.get(name, 16)

        ws = wb.active
        ws.title = "Report schedule"
        sheet(ws, rows)
        master = self.db.all()
        for m in master:
            m["flag"] = "reported" if self.db.previously_reported(m["authority_id"], m["reference"], "") else "not yet reported"
        sheet(wb.create_sheet("Master register"), master)
        ch = wb.create_sheet("Changes")
        ch.append(["Authority", "Reference", "Detected", "Field", "Previous", "New"])
        for c in self.db.changes_since("0000"):
            ch.append([c["authority_id"], c["reference"], c["detected_at"], c["field"], c["old_value"], c["new_value"]])
        cov = wb.create_sheet("Coverage audit")
        cov.append(["Run", "Authority", "Source", "Official", "OK", "Scanned", "Matched", "Error", "Checked at (UTC)"])
        for c in self.db.checks_between(self.start.isoformat(), self.d.isoformat()):
            cov.append([c["run_id"], c["authority_id"], c["source"], bool(c["official"]), bool(c["ok"]),
                        c["scanned"], c["matched"], c["error"], c["checked_at"]])
        for w in (ch, cov):
            for c in w[1]:
                c.fill, c.font = hdr_fill, hdr_font
        wb.save(path)

    # ------------------------------------------------------------ run
    def run(self, record: bool = True) -> tuple[Path, Path, list[dict]]:
        rows = self.select()
        out = self.s.path("reports_dir")
        out.mkdir(parents=True, exist_ok=True)
        stem = f"NW_Planning_Intelligence_{self.d.isoformat()}"
        md, xl = out / f"{stem}.md", out / f"{stem}.xlsx"
        md.write_text(self.build_markdown(rows))
        self.build_excel(rows, xl)
        if record:
            self.db.log_report(self.report_id, self.d.isoformat(),
                               [(r["authority_id"], r["reference"], r["flag"]) for r in rows])
        return md, xl, rows
