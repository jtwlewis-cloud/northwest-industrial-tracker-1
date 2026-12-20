"""Planning Inspectorate – Nationally Significant Infrastructure Projects register.

Scrapes the public project search for the North West and Wales regions and
keeps projects whose name/description indicates data centre, logistics (SRFI),
industrial or associated power infrastructure. Each project is stored under
authority_id 'pins_nsip' with its PINS case reference.
"""
from __future__ import annotations

import re

from bs4 import BeautifulSoup

from ..http import FetchError, Http
from ..models import Application
from .base import SourceResult

BASE = "https://national-infrastructure-consenting.planninginspectorate.gov.uk"
REGIONS = {"north_west": "north_west", "wales": "adjacent"}


def parse_project_list(html: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for a in soup.select("a[href*='/projects/']"):
        href = a.get("href", "")
        m = re.search(r"/projects/([A-Z]{2}\d{6,8})", href)
        if not m:
            continue
        block = a.find_parent(["tr", "li", "article"]) or a
        cells = [re.sub(r"\s+", " ", td.get_text(" ")).strip() for td in block.find_all("td")]
        out.append({"reference": m.group(1), "name": re.sub(r"\s+", " ", a.get_text(" ")).strip(),
                    "applicant": cells[1] if len(cells) > 1 else None,
                    "stage": cells[2] if len(cells) > 2 else None,
                    "text": " – ".join(cells) or re.sub(r"\s+", " ", block.get_text(" ")).strip(),
                    "url": href if href.startswith("http") else BASE + href})
    seen, uniq = set(), []
    for o in out:
        if o["reference"] not in seen:
            seen.add(o["reference"])
            uniq.append(o)
    return uniq


def search_nsip(http: Http, screen) -> SourceResult:
    res = SourceResult("pins_nsip", "pins", ok=False)
    try:
        for region_key, region in REGIONS.items():
            html = http.get(f"{BASE}/project-search", params={"region": region_key, "itemsPerPage": 100}).text
            projects = parse_project_list(html)
            res.scanned += len(projects)
            for p in projects:
                if not screen(p["name"] + " " + p["text"], ""):
                    continue
                res.applications.append(Application(
                    authority_id="pins_nsip", authority_name="Planning Inspectorate (NSIP)",
                    reference=p["reference"], description=p["name"], applicant=p.get("applicant"),
                    status=p.get("stage"),
                    address=p["name"], url=p["url"], source="pins", source_is_official=True,
                    application_type="Nationally Significant Infrastructure Project (DCO)",
                    region=region, sub_region="NSIP – " + region_key.replace("_", " ").title()))
    except FetchError as e:
        res.error = str(e)
        return res
    res.ok = True
    return res
