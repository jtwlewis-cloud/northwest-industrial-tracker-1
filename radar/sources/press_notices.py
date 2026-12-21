"""Statutory planning press notices via the Public Notice Portal (publicnoticeportal.uk).

Councils must advertise major applications (and listed building, conservation area,
departure and EIA applications) in a local newspaper. The News Media Association's
Public Notice Portal republishes those notices as text. This is a SECONDARY source
used chiefly for councils whose portals block cloud servers (e.g. Warrington, Liverpool,
Cheshire East): it catches the larger schemes, typically one to three weeks after
validation, but not minor applications.

Method (permitted by the site's robots.txt, which publishes these sitemaps):
  1. read the active-notices sitemap, keep planning notices whose lastmod is in the window;
  2. fetch each notice once (cached by notice id), keep those with North West / North Wales
     postcodes;
  3. attribute to an authority from the council name in the notice text;
  4. split multi-application notices into individual applications where the notice uses
     "Application No / Location / Proposal / Applicant" fields; otherwise keep the notice
     as a single record.
"""
from __future__ import annotations

import json
import logging
import re
from datetime import date

from bs4 import BeautifulSoup

from ..http import FetchError, Http
from ..models import Application
from .base import SourceResult

log = logging.getLogger("radar.press")
SITEMAP = "https://publicnoticeportal.uk/dynamic-sitemaps/active-notices.xml"

NW_AREAS = {"M", "WA", "WN", "BL", "OL", "SK", "L", "CH", "CW", "PR", "BB", "FY", "LA", "CA"}
ADJ_AREAS = {"LL"}
POSTCODE = re.compile(r"\b([A-Z]{1,2})(\d[A-Z\d]?)\s*(\d[A-Z]{2})\b")

FIELD_LABELS = ["Reason for notice", "Application No", "Application Number", "Application Ref", "Reference",
                "Application Type", "Location", "Site Address", "Address", "Proposal", "Description", "Applicant"]


def _alias(name: str) -> list[str]:
    n = re.sub(r"\(.*?\)", "", name.lower())
    parts = re.split(r"\s*&\s*|\s+and\s+(?=[a-z]+ (?:borough|council))", n)
    out = []
    for p in parts:
        p = re.sub(r"\b(metropolitan|borough|city|county|district|council|national park authority|of)\b", " ", p)
        p = re.sub(r"\s+", " ", p).strip()
        if p:
            out.append(p)
    return out


def council_matcher(authorities):
    pats = []
    for a in authorities:
        for al in _alias(a.name):
            pats.append((a, re.compile(
                rf"\b{re.escape(al)}\s+(?:metropolitan\s+)?(?:(?:city|borough|county|district)\s+)*council\b", re.I)))
        if a.id == "lake_district_npa":
            pats.append((a, re.compile(r"lake district national park", re.I)))
    return pats


def parse_notice(html: str) -> dict:
    soup = BeautifulSoup(html, "lxml")
    text = re.sub(r"\s+", " ", soup.get_text(" "))
    title = re.search(r"View AI Explainer (.*?) (?:[A-Z]{1,2}\d[A-Z\d]? ?\d[A-Z]{2}|•)", text)
    pub = re.search(r"Published (\d{2}/\d{2}/\d{2})\s*(.*?)\s*•", text)
    body = text
    m = re.search(r"What is planned\?(.*?)(?:Need to publish a public notice\?|Open to feedback|About Us)", text)
    if m:
        body = m.group(1).strip()
    return {"title": title.group(1).strip() if title else "", "published": pub.group(1) if pub else None,
            "newspaper": pub.group(2).strip() if pub else None, "body": body,
            "postcodes": [f"{a}{b} {c}" for a, b, c in POSTCODE.findall(text)]}


def split_applications(body: str) -> list[dict]:
    """Split a multi-application notice into dicts of labelled fields."""
    labels = "|".join(re.escape(l) for l in FIELD_LABELS)
    toks = re.split(rf"\b({labels})\s*:\s*", body)
    if len(toks) < 5:
        return []
    apps, cur = [], {}
    for i in range(1, len(toks) - 1, 2):
        key, val = toks[i].lower(), toks[i + 1].strip()
        key = {"application number": "application no", "application ref": "application no", "reference": "application no",
               "site address": "location", "address": "location", "description": "proposal"}.get(key, key)
        if key in cur and key in ("application no", "reason for notice"):
            apps.append(cur)
            cur = {}
        cur[key] = val
    if cur:
        apps.append(cur)
    return [a for a in apps if a.get("application no") or a.get("proposal")]


REF = re.compile(r"(?<![\w/])((?:[A-Z]{1,4}/)?\d{1,4}[A-Z]{0,5}/\d{2,6}(?:/[A-Z0-9]{1,8})?)(?![\w/])")
PARENT_CTX = re.compile(r"(approved|permission|approval|condition|amended by|planning ref\.?|pursuant to|"
                        r"reference|ref\. no\.?|application ref|under ref|of|and|LBC)\s*$", re.I)
DATE_LIKE = re.compile(r"^\d{1,2}/\d{1,2}/\d{2,4}$")


def split_by_reference(body: str) -> list[dict]:
    """Split free-format notices on application references (e.g. Wigan, Wirral, Liverpool, LDNPA)."""
    refs = []
    for m in REF.finditer(body):
        ref = m.group(1)
        if DATE_LIKE.match(ref):
            continue
        before = body[max(0, m.start() - 30):m.start()]
        if re.search(r"Ref:\s*$", before):          # "Ref: APP/26/01084" labels the application itself
            refs.append(m)
            continue
        if PARENT_CTX.search(before) or (refs and m.start() - refs[-1].end() < 12):
            continue
        refs.append(m)
    if not refs:
        return []
    # Direction: references labelled "Ref:" or trailing " - REF" follow their text; otherwise they lead it.
    follows = sum(bool(re.search(r"(Ref:|\s-)\s*$", body[max(0, m.start() - 8):m.start()])) for m in refs) > len(refs) / 2
    out, tails = [], {}
    if follows:   # descriptors after a trailing ref ("Full Planning Permission Major application") belong to it
        for i, m in enumerate(refs):
            nxt = refs[i + 1].start() if i + 1 < len(refs) else len(body)
            chunk = body[m.end():min(nxt, m.end() + 110)]
            cut = re.search(r"\(|\b(?:Mr|Mrs|Ms|Miss|Dr)\b", chunk)
            tails[i] = chunk[:cut.start()] if cut else chunk[:70]
    for i, m in enumerate(refs):
        if follows:
            start = (refs[i - 1].end() + len(tails[i - 1])) if i else max(0, m.start() - 900)
            seg = body[start:m.start()]
            seg = re.split(r"have been received[:\-\s]*|Description of Proposal and Application Reference|"
                           r"This application affects the following", seg)[-1]
            tail = tails[i]
        else:
            end = refs[i + 1].start() if i + 1 < len(refs) else min(len(body), m.end() + 1200)
            seg = body[m.end():end]
            tail = ""
        seg = seg.strip(" .-:;")
        pc = POSTCODE.search(seg)
        appl = re.search(r"Applicant:?\s+(?!Major\b)([A-Z][^.;]{2,80}?)(?:[.;]|\s{2}|$)", seg) or re.search(r"^\(([^)]{3,80})\)", seg)
        out.append({"application no": m.group(1), "proposal": seg[:1500],
                    "location": seg[:pc.end()] if pc and pc.end() < 250 else "",
                    "applicant": appl.group(1).strip() if appl else None,
                    "reason for notice": "major application" if re.search(r"\bmajor\b", (tail if follows else seg), re.I) else "",
                    "application type": tail.strip() or None})
    return out


MAJOR_NOISE = re.compile(r"stadium|school|hospital|church|chapel|hotel|retail|food ?store|supermarket|leisure|"
                         r"dwelling|apartment|residential|flats|care home|livestock|agricultur|poultry|farm", re.I)


def _pub_iso(p: str | None) -> str | None:
    if not p:
        return None
    d, m, y = p.split("/")
    return f"20{y}-{m}-{d}"


def search_press_notices(http: Http, settings, start: date, end: date, screen) -> SourceResult:
    res = SourceResult("press_notices", "press", ok=False, official=False)
    cache_path = settings.path("database").parent / "press_notice_cache.json"
    cache = json.loads(cache_path.read_text()) if cache_path.exists() else {}
    matchers = council_matcher(settings.authorities)
    try:
        xml = http.get(SITEMAP).text
    except FetchError as e:
        res.error = f"Public Notice Portal sitemap unavailable: {e}"
        return res
    rows = re.findall(r"<loc>(https://publicnoticeportal\.uk/notice/planning/([0-9a-f]+))</loc>\s*<lastmod>([^<]+)</lastmod>", xml)
    rows = [(u, i, d) for u, i, d in rows if start.isoformat() <= d[:10] <= end.isoformat()]
    res.scanned = len(rows)
    fetched = failed = 0
    for url, nid, lastmod in rows:
        if nid in cache:
            n = cache[nid]
        else:
            try:
                n = parse_notice(http.get(url).text)
                fetched += 1
            except FetchError as e:
                failed += 1
                log.warning("Notice %s not retrieved: %s", nid, e)
                continue
            n = {k: n[k] for k in ("title", "published", "newspaper", "body", "postcodes")}
            areas = {POSTCODE.match(p.replace(" ", " ")).group(1) for p in n["postcodes"] if POSTCODE.match(p)}
            n["region"] = "north_west" if areas & NW_AREAS else ("adjacent" if areas & ADJ_AREAS else None)
            if not n["region"]:
                n["body"] = ""          # keep the cache small for notices outside the region
            cache[nid] = n
        if not n.get("region"):
            continue
        auth = next((a for a, p in matchers if p.search(n["body"])), None)
        if auth is None:
            res.notes.append(f"Unattributed NW notice {nid}: {n['title'][:80]}")
            continue
        labelled = split_applications(n["body"])
        parts = (labelled if len(labelled) >= 1 and all(p.get("application no") for p in labelled) else
                 split_by_reference(n["body"])) or [{"proposal": n["body"][:1500], "location": n["title"]}]
        for i, p in enumerate(parts):
            ref = (p.get("application no") or "").split(" and ")[0].strip(" .") or f"PNP-{nid}-{i + 1}"
            desc = p.get("proposal") or ""
            addr = p.get("location") or n["title"]
            major = bool(re.search(r"\bmajor\b", f"{p.get('reason for notice', '')} {p.get('application type', '')}", re.I))
            if not screen(desc, addr) and not (major and not MAJOR_NOISE.search(desc)):
                continue
            pc = POSTCODE.search(addr or "")
            res.applications.append(Application(
                authority_id=auth.id, authority_name=auth.name, reference=ref, description=desc, address=addr,
                postcode=f"{pc.group(1)}{pc.group(2)} {pc.group(3)}" if pc else None,
                application_type=p.get("application type"), applicant=p.get("applicant"),
                status=f"Advertised {n['published']} ({n.get('newspaper') or 'local press'})",
                url=url, source="press", source_is_official=False, region=auth.region, sub_region=auth.sub_region,
                extraction_notes=[f"Statutory press notice published {n['published']} in {n.get('newspaper')}; "
                                  f"reason: {p.get('reason for notice', 'not stated')}"],
                raw={"press_notice_published": _pub_iso(n["published"]), "notice_id": nid}))
    cache_path.write_text(json.dumps(cache))
    res.notes.append(f"{fetched} new notices read, {failed} failed, {len(rows)} in window")
    res.ok = failed < max(5, len(rows) // 4)
    if not res.ok:
        res.error = f"{failed} of {len(rows)} notices could not be retrieved"
    return res
